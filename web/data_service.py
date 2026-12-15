import time
import tempfile
import logging

from pathlib import Path
from threading import Lock
from datetime import datetime, timezone

import pandas as pd

from storage import ObjectStorage


logger = logging.getLogger(__name__)

CACHE_TTL = 120

SOURCE_FILES = {
    "sales": "reports/enriched_sales.parquet",
    "weather": "normalized/weather.parquet",
    "air_quality": "normalized/air_quality.parquet",
    "exchange_rates": "normalized/exchange_rates.parquet",
    "metals": "normalized/metals.parquet",
    "key_rate": "normalized/key_rate.parquet",
    "news_daily": "normalized/news_daily.parquet"
}

WEATHER_DAILY_FIELDS = [
    "date",
    "city",
    "city_name",
    "temperature_mean",
    "temperature_min",
    "temperature_max",
    "apparent_temperature_mean",
    "humidity_mean",
    "precipitation_total",
    "rain_total",
    "snowfall_total",
    "pressure_mean",
    "cloud_cover_mean",
    "wind_speed_mean",
    "wind_speed_max",
    "weather_available"
]

AIR_DAILY_FIELDS = [
    "date",
    "city",
    "city_name",
    "pm2_5_mean",
    "pm10_mean",
    "carbon_monoxide_mean",
    "nitrogen_dioxide_mean",
    "sulphur_dioxide_mean",
    "ozone_mean",
    "dust_mean",
    "aerosol_mean",
    "uv_index_max",
    "european_aqi_mean",
    "european_aqi_max",
    "us_aqi_mean",
    "air_quality_available"
]


class DataService:

    def __init__(self):
        self._data = {}
        self._lock = Lock()
        self._next_refresh = 0
        self.updated_at = None
        self.stale = False

    def load(self):
        storage = ObjectStorage()

        result = {}

        with tempfile.TemporaryDirectory() as directory:

            for name, key in SOURCE_FILES.items():

                path = Path(directory) / f"{name}.parquet"

                storage.download_file(key, path)

                df = pd.read_parquet(path)

                df["date"] = pd.to_datetime(
                    df["date"]
                ).dt.strftime("%Y-%m-%d")

                result[name] = df

        sales = result["sales"]

        result["weather_daily"] = (
            sales[WEATHER_DAILY_FIELDS]
            .drop_duplicates(subset=["date", "city"])
            .sort_values(["date", "city"])
            .reset_index(drop=True)
        )

        result["air_quality_daily"] = (
            sales[AIR_DAILY_FIELDS]
            .drop_duplicates(subset=["date", "city"])
            .sort_values(["date", "city"])
            .reset_index(drop=True)
        )

        return result

    def get_data(self):

        with self._lock:

            now = time.monotonic()

            if self._data and now < self._next_refresh:
                return self._data

            try:
                new_data = self.load()

                self._data = new_data

                self.updated_at = datetime.now(
                    timezone.utc
                ).isoformat()

                self.stale = False

                self._next_refresh = (
                    time.monotonic() + CACHE_TTL
                )

                logger.info("Data cache updated")

            except Exception as error:

                logger.warning(
                    "Cache refresh failed: %s",
                    type(error).__name__
                )

                self.stale = True

                if not self._data:
                    raise

                self._next_refresh = (
                    time.monotonic() + 30
                )

            return self._data


data_service = DataService()
