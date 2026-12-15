import csv
import io
import re
import math
import time
import zipfile
import argparse
import tempfile

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

from botocore.exceptions import ClientError

from config import START_DATE, END_DATE

from storage import ObjectStorage
from collector.sources.finance import save_dataset
from collector.sources.weather import create_session


BASE_URL = "https://data.gdeltproject.org/gkg"

TOPICS = {
    "economy": (
        "Экономика",
        r"ECON|ECONOM|INFLATION|MONETARY|BANKING|GDP"
    ),
    "technology": (
        "Технологии",
        r"TECHNOLOGY|INNOVATION|SEMICONDUCTOR|"
        r"ARTIFICIAL_INTELLIGENCE|CYBER|COMPUTING|ICT"
    ),
    "retail": (
        "Торговля",
        r"RETAIL|CONSUMER|ECOMMERCE|E_COMMERCE|"
        r"SHOPPING|WHOLESALE|TRADE"
    ),
    "logistics": (
        "Логистика",
        r"LOGISTIC|SUPPLY_CHAIN|TRANSPORT|"
        r"SHIPPING|FREIGHT|PORTS"
    ),
    "energy": (
        "Энергетика",
        r"ENERGY|OIL|PETROLEUM|NATURAL_GAS|"
        r"ELECTRICITY|RENEWABLE"
    )
}

PATTERNS = {
    topic: re.compile(
        r"(?:^|_)(?:" + pattern + r")",
        re.IGNORECASE
    )
    for topic, (_, pattern) in TOPICS.items()
}

DEFAULT_COLUMNS = [
    "DATE",
    "NUMARTS",
    "COUNTS",
    "THEMES",
    "LOCATIONS",
    "PERSONS",
    "ORGANIZATIONS",
    "TONE",
    "CAMEOEVENTIDS",
    "SOURCES",
    "SOURCEURLS"
]

csv.field_size_limit(16 * 1024 * 1024)


def download_archive(session, day, destination):
    filename = day.strftime("%Y%m%d") + ".gkg.csv.zip"

    url = f"{BASE_URL}/{filename}"

    with session.get(
        url,
        stream=True,
        timeout=(20, 120)
    ) as response:

        if response.status_code == 404:
            return False

        response.raise_for_status()

        with open(destination, "wb") as file:
            for chunk in response.iter_content(
                chunk_size=1024 * 1024
            ):
                if chunk:
                    file.write(chunk)

    return True


def process_archive(path):
    counters = {
        topic: {
            "count": 0,
            "tone_sum": 0.0,
            "tone_weight": 0
        }
        for topic in TOPICS
    }

    total_articles = 0
    processed_rows = 0
    invalid_rows = 0

    with zipfile.ZipFile(path) as archive:

        filenames = [
            name for name in archive.namelist()
            if name.lower().endswith(".csv")
        ]

        if not filenames:
            raise ValueError("CSV file not found")

        with archive.open(filenames[0]) as binary:

            with io.TextIOWrapper(
                binary,
                encoding="utf-8-sig",
                errors="replace",
                newline=""
            ) as file:

                reader = csv.reader(
                    file,
                    delimiter="\t",
                    quoting=csv.QUOTE_NONE
                )

                first_row = next(reader)

                if first_row[0].strip().isdigit():
                    columns = DEFAULT_COLUMNS

                    from itertools import chain

                    reader = chain(
                        [first_row],
                        reader
                    )

                else:
                    columns = [
                        col.strip().upper()
                        for col in first_row
                    ]

                required = ["NUMARTS", "THEMES", "TONE"]

                if not all(
                    col in columns for col in required
                ):
                    raise ValueError(
                        f"Unexpected GKG columns: {columns}"
                    )

                num_index = columns.index("NUMARTS")
                themes_index = columns.index("THEMES")
                tone_index = columns.index("TONE")

                max_index = max(
                    num_index,
                    themes_index,
                    tone_index
                )

                for row in reader:

                    if len(row) <= max_index:
                        invalid_rows += 1
                        continue

                    try:
                        count = int(row[num_index])

                        if count <= 0:
                            raise ValueError()

                    except ValueError:
                        invalid_rows += 1
                        continue

                    processed_rows += 1
                    total_articles += count

                    themes = row[themes_index].split(";")

                    try:
                        tone = float(
                            row[tone_index].split(",")[0]
                        )

                        if not math.isfinite(tone):
                            tone = None

                    except (ValueError, IndexError):
                        tone = None

                    for topic, pattern in PATTERNS.items():

                        matched = any(
                            pattern.search(theme)
                            for theme in themes
                        )

                        if not matched:
                            continue

                        stats = counters[topic]

                        stats["count"] += count

                        if tone is not None:
                            stats["tone_sum"] += tone * count
                            stats["tone_weight"] += count

    if total_articles == 0:
        raise ValueError("Archive contains no valid records")

    topics = {}

    for topic, stats in counters.items():

        weight = stats["tone_weight"]

        average_tone = (
            stats["tone_sum"] / weight
            if weight > 0 else None
        )

        topics[topic] = {
            "news_count": stats["count"],
            "average_tone": average_tone,
            "coverage_percent": (
                stats["count"] / total_articles * 100
            )
        }

    return {
        "total_articles": total_articles,
        "processed_rows": processed_rows,
        "invalid_rows": invalid_rows,
        "topics": topics
    }


def collect_day(storage, session, day, keep_raw=False):

    day_code = day.strftime("%Y%m%d")

    cache_key = f"cache/news_gkg/v1/{day_code}.json"

    try:
        result = storage.download_json(cache_key)

        return result, "CACHE"

    except ClientError as error:

        code = error.response["Error"]["Code"]

        if code not in (
            "NoSuchKey",
            "404",
            "NotFound"
        ):
            raise

    with tempfile.TemporaryDirectory() as directory:

        archive_path = (
            Path(directory) / f"{day_code}.gkg.csv.zip"
        )

        available = download_archive(
            session,
            day,
            archive_path
        )

        if not available:
            return None, "NOT_AVAILABLE"

        result = process_archive(archive_path)

        result["date"] = day.isoformat()

        result["archive_bytes"] = (
            archive_path.stat().st_size
        )

        result["source_url"] = (
            f"{BASE_URL}/{archive_path.name}"
        )

        if keep_raw:
            storage.upload_file(
                archive_path,
                f"raw/news_gkg/sample/{archive_path.name}"
            )

        storage.upload_json(
            cache_key,
            result
        )

    return result, "ARCHIVE"


def collect_news(
    start_date=START_DATE,
    end_date=END_DATE,
    test=False
):
    storage = ObjectStorage()

    started = time.perf_counter()

    records = []

    successful_days = 0
    errors = 0

    print("=" * 65)
    print("MARKETPULSE - GDELT GKG COLLECTION")
    print("=" * 65)

    print(f"Period: {start_date} - {end_date}")
    print(f"Topics: {len(TOPICS)}")

    with create_session() as session:

        day = start_date

        while day <= end_date:

            try:
                result, status = collect_day(
                    storage,
                    session,
                    day,
                    keep_raw=(day == start_date)
                )

            except (
                requests.RequestException,
                ValueError,
                zipfile.BadZipFile
            ) as error:

                result = None
                status = "ERROR"

                print(f"[ERROR] {day}: {error}")

            if result is not None:

                successful_days += 1

                print(
                    f"[OK] {day} | {status} | "
                    f"{result['total_articles']:,} documents | "
                    f"{result['processed_rows']:,} groups",
                    flush=True
                )

            else:
                errors += 1

                print(
                    f"[WARN] {day} | {status}",
                    flush=True
                )

            for topic, (name, pattern) in TOPICS.items():

                stats = (
                    result["topics"][topic]
                    if result is not None else {}
                )

                records.append({
                    "date": day,
                    "topic": topic,
                    "topic_name": name,
                    "news_count": stats.get("news_count"),
                    "total_articles": (
                        result["total_articles"]
                        if result is not None else None
                    ),
                    "coverage_percent": stats.get(
                        "coverage_percent"
                    ),
                    "average_tone": stats.get(
                        "average_tone"
                    ),
                    "query": pattern,
                    "timezone": "UTC",
                    "source": "GDELT GKG 1.0",
                    "data_available": result is not None
                })

            day += timedelta(days=1)

    df = pd.DataFrame(records)

    df = df.sort_values(
        ["topic", "date"]
    ).reset_index(drop=True)

    print("\n" + "=" * 65)
    print("NEWS COLLECTION SUMMARY")
    print("=" * 65)

    expected_days = (end_date - start_date).days + 1

    print(f"Expected days: {expected_days}")
    print(f"Available days: {successful_days}")
    print(f"Unavailable days: {errors}")
    print(f"Total rows: {len(df)}")

    print("\nStatistics by topic:")

    print(
        df.groupby("topic_name").agg(
            available_days=("data_available", "sum"),
            mean_count=("news_count", "mean"),
            mean_coverage=("coverage_percent", "mean"),
            mean_tone=("average_tone", "mean")
        ).round(3)
    )

    print("\nMissing values:")
    print(df.isna().sum())

    if successful_days == 0:
        raise RuntimeError("No news archives processed")

    if not test:
        save_dataset(
            storage,
            df,
            "news_daily"
        )

    print(
        f"\nDuration: "
        f"{time.perf_counter() - started:.2f} seconds"
    )

    print(
        "TEST COMPLETED"
        if test else "NEWS COLLECTION COMPLETED"
    )

    return df


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--test",
        action="store_true"
    )

    args = parser.parse_args()

    if args.test:
        collect_news(
            start_date=date(2026, 9, 16),
            end_date=date(2026, 9, 16),
            test=True
        )

    else:
        collect_news()
