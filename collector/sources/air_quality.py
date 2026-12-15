import json
import time

import pandas as pd

from botocore.exceptions import ClientError

from config import (
    CITIES,
    START_DATE,
    END_DATE,
    TIMEZONE,
    RAW_DIR,
    NORMALIZED_DIR
)

from storage import ObjectStorage
from collector.sources.weather import create_session


API_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

AIR_QUALITY_FIELDS = [
    "pm2_5",
    "pm10",
    "carbon_monoxide",
    "nitrogen_dioxide",
    "sulphur_dioxide",
    "ozone",
    "dust",
    "aerosol_optical_depth",
    "uv_index",
    "european_aqi",
    "us_aqi"
]


def fetch_air_quality(session, city, start_date, end_date):
    params = {
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "hourly": ",".join(AIR_QUALITY_FIELDS),
        "timezone": TIMEZONE,
        "domains": "cams_global"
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


def normalize_air_quality(data, city_code, city):
    df = pd.DataFrame(data["hourly"])

    df = df.rename(columns={
        "time": "timestamp"
    })

    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["date"] = df["timestamp"].dt.date

    df["city"] = city_code
    df["city_name"] = city["name"]
    df["latitude"] = city["latitude"]
    df["longitude"] = city["longitude"]
    df["timezone"] = TIMEZONE
    df["source"] = "Open-Meteo Air Quality / CAMS Global"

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
        *AIR_QUALITY_FIELDS,
        "timezone",
        "source"
    ]

    return df[columns]


def validate_air_quality(df, start_date, end_date):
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

    if df["pm2_5"].isna().all():
        raise ValueError("PM2.5 data is unavailable")

    if df["pm10"].isna().all():
        raise ValueError("PM10 data is unavailable")


def collect_air_quality(
    start_date=START_DATE,
    end_date=END_DATE
):
    storage = ObjectStorage()

    frames = []

    period = f"{start_date}_{end_date}"

    local_raw_dir = RAW_DIR / "air_quality" / period

    local_raw_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    NORMALIZED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)
    print("MARKETPULSE - AIR QUALITY DATA COLLECTION")
    print("=" * 65)

    print(f"Period: {start_date} - {end_date}")
    print(f"Cities: {len(CITIES)}")

    with create_session() as session:

        for city_code, city in CITIES.items():
            started = time.perf_counter()

            print(f"\nCollecting: {city['name']}")

            key = (
                f"raw/air_quality/{period}/"
                f"{city_code}.json"
            )

            try:
                data = storage.download_json(key)
                origin = "CACHE"

            except ClientError as error:
                code = error.response["Error"]["Code"]

                if code not in (
                    "NoSuchKey",
                    "404",
                    "NotFound"
                ):
                    raise

                data = fetch_air_quality(
                    session,
                    city,
                    start_date,
                    end_date
                )

                origin = "API"

            df = normalize_air_quality(
                data,
                city_code,
                city
            )

            validate_air_quality(
                df,
                start_date,
                end_date
            )

            if origin == "API":
                storage.upload_json(key, data)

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

            missing = df.isna().sum().sum()

            print(f"Missing values: {missing}")
            print("[OK] Raw JSON available in Object Storage")
            print(f"[OK] Duration: {elapsed:.2f} seconds")

    result = pd.concat(
        frames,
        ignore_index=True
    )

    result = result.sort_values(
        ["city", "timestamp"]
    ).reset_index(drop=True)

    csv_path = NORMALIZED_DIR / "air_quality.csv"
    parquet_path = NORMALIZED_DIR / "air_quality.parquet"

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
        "normalized/air_quality.csv"
    )

    storage.upload_file(
        parquet_path,
        "normalized/air_quality.parquet"
    )

    print("\n" + "=" * 65)
    print("COLLECTION SUMMARY")
    print("=" * 65)

    print(f"Total records: {len(result)}")
    print(f"Total columns: {len(result.columns)}")

    print("\nRecords by city:")
    print(result.groupby("city_name").size())

    print("\nAverage pollutant concentrations:")

    print(
        result.groupby("city_name")[
            ["pm2_5", "pm10", "nitrogen_dioxide", "ozone"]
        ].mean().round(2)
    )

    print("\nEuropean AQI statistics:")

    print(
        result.groupby("city_name")["european_aqi"]
        .agg(["min", "mean", "max"])
        .round(2)
    )

    print("\nMissing values:")
    print(result.isna().sum())

    print(f"\nCSV size: {csv_path.stat().st_size:,} bytes")
    print(f"Parquet size: {parquet_path.stat().st_size:,} bytes")

    print("\n[OK] Normalized files uploaded")
    print("AIR QUALITY COLLECTION COMPLETED")

    return result


if __name__ == "__main__":
    collect_air_quality()
