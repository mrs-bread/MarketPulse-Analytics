import time

import requests
import pandas as pd

from botocore.exceptions import ClientError
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import (
    CITIES,
    START_DATE,
    END_DATE,
    TIMEZONE,
    RAW_DIR,
    NORMALIZED_DIR
)

from storage import ObjectStorage


API_URL = "https://archive-api.open-meteo.com/v1/archive"

WEATHER_FIELDS = [
    "temperature_2m",
    "relative_humidity_2m",
    "apparent_temperature",
    "precipitation",
    "rain",
    "snowfall",
    "pressure_msl",
    "cloud_cover",
    "wind_speed_10m",
    "wind_direction_10m",
    "weather_code"
]


def create_session():
    retry = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )

    session = requests.Session()

    session.mount(
        "https://",
        HTTPAdapter(max_retries=retry)
    )

    return session


def fetch_weather(session, city, start_date, end_date):
    params = {
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "hourly": ",".join(WEATHER_FIELDS),
        "timezone": TIMEZONE
    }

    response = session.get(
        API_URL,
        params=params,
        timeout=120
    )

    response.raise_for_status()

    data = response.json()

    if data.get("error"):
        raise RuntimeError(data.get("reason"))

    return data


def normalize_weather(data, city_code, city):
    df = pd.DataFrame(data["hourly"])

    df = df.rename(columns={
        "time": "timestamp",
        "temperature_2m": "temperature",
        "relative_humidity_2m": "humidity",
        "pressure_msl": "pressure",
        "wind_speed_10m": "wind_speed",
        "wind_direction_10m": "wind_direction"
    })

    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["date"] = df["timestamp"].dt.date

    df["city"] = city_code
    df["city_name"] = city["name"]
    df["latitude"] = city["latitude"]
    df["longitude"] = city["longitude"]
    df["timezone"] = TIMEZONE
    df["source"] = "Open-Meteo Historical"

    df = df.drop_duplicates(
        subset=["city", "timestamp"]
    )

    columns = [
        "timestamp",
        "date",
        "city",
        "city_name",
        "latitude",
        "longitude",
        "temperature",
        "humidity",
        "apparent_temperature",
        "precipitation",
        "rain",
        "snowfall",
        "pressure",
        "cloud_cover",
        "wind_speed",
        "wind_direction",
        "weather_code",
        "timezone",
        "source"
    ]

    return df[columns]


def validate_weather(df, start_date, end_date):
    expected = pd.date_range(
        start=start_date.isoformat(),
        end=end_date.isoformat() + " 23:00:00",
        freq="h"
    )

    actual = pd.DatetimeIndex(df["timestamp"])

    missing = expected.difference(actual)
    extra = actual.difference(expected)

    if len(missing) or len(extra):
        raise ValueError(
            f"Missing hours: {len(missing)}, "
            f"Unexpected hours: {len(extra)}"
        )

    if df["temperature"].isna().any():
        raise ValueError("Missing temperature values")


def collect_weather(
    start_date=START_DATE,
    end_date=END_DATE
):
    storage = ObjectStorage()
    session = create_session()

    frames = []

    period = f"{start_date}_{end_date}"

    local_raw_dir = RAW_DIR / "weather" / period
    local_raw_dir.mkdir(parents=True, exist_ok=True)

    NORMALIZED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)
    print("MARKETPULSE - WEATHER DATA COLLECTION")
    print("=" * 65)

    print(f"Period: {start_date} - {end_date}")
    print(f"Cities: {len(CITIES)}")

    for city_code, city in CITIES.items():
        started = time.perf_counter()

        print(f"\nCollecting: {city['name']}")

        key = f"raw/weather/{period}/{city_code}.json"

        try:
            data = storage.download_json(key)
            origin = "CACHE"

        except ClientError as error:
            code = error.response["Error"]["Code"]

            if code not in ("NoSuchKey", "404", "NotFound"):
                raise

            data = fetch_weather(
                session,
                city,
                start_date,
                end_date
            )

            origin = "API"

        df = normalize_weather(
            data,
            city_code,
            city
        )

        validate_weather(
            df,
            start_date,
            end_date
        )

        if origin == "API":
            storage.upload_json(key, data)

        import json

        local_file = local_raw_dir / f"{city_code}.json"

        local_file.write_text(
            json.dumps(
                data,
                ensure_ascii=False,
                indent=2
            ),
            encoding="utf-8"
        )

        frames.append(df)

        elapsed = time.perf_counter() - started

        print(f"[OK] Source: {origin}")
        print(f"[OK] Records: {len(df)}")
        print(f"[OK] Missing values: {df.isna().sum().sum()}")
        print(f"[OK] Raw JSON saved to Object Storage")
        print(f"[OK] Duration: {elapsed:.2f} seconds")

    session.close()

    result = pd.concat(
        frames,
        ignore_index=True
    )

    result = result.sort_values(
        ["city", "timestamp"]
    ).reset_index(drop=True)

    csv_path = NORMALIZED_DIR / "weather.csv"
    parquet_path = NORMALIZED_DIR / "weather.parquet"

    result.to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig"
    )

    result.to_parquet(
        parquet_path,
        index=False
    )

    storage.upload_file(
        csv_path,
        "normalized/weather.csv"
    )

    storage.upload_file(
        parquet_path,
        "normalized/weather.parquet"
    )

    print("\n" + "=" * 65)
    print("COLLECTION SUMMARY")
    print("=" * 65)

    print(f"Total records: {len(result)}")
    print(f"Total columns: {len(result.columns)}")

    print("\nRecords by city:")
    print(result.groupby("city_name").size())

    print("\nTemperature statistics:")
    print(
        result.groupby("city_name")["temperature"]
        .agg(["min", "mean", "max"])
        .round(2)
    )

    print("\nMissing values:")
    print(result.isna().sum())

    print(f"\nCSV size: {csv_path.stat().st_size:,} bytes")
    print(f"Parquet size: {parquet_path.stat().st_size:,} bytes")

    print("\n[OK] Normalized files uploaded")
    print("WEATHER COLLECTION COMPLETED")

    return result


if __name__ == "__main__":
    collect_weather()
