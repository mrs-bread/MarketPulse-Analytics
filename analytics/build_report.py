import time
import math

import duckdb
import pandas as pd

from config import (
    BASE_DIR,
    NORMALIZED_DIR,
    INTERNAL_DIR,
    REPORTS_DIR
)

from storage import ObjectStorage


DATASETS = {
    "weather": (
        "normalized/weather.parquet",
        NORMALIZED_DIR / "weather.parquet",
        ["date", "city", "timestamp"]
    ),
    "air_quality": (
        "normalized/air_quality.parquet",
        NORMALIZED_DIR / "air_quality.parquet",
        ["date", "city", "timestamp"]
    ),
    "exchange_rates": (
        "normalized/exchange_rates.parquet",
        NORMALIZED_DIR / "exchange_rates.parquet",
        ["date", "currency"]
    ),
    "metals": (
        "normalized/metals.parquet",
        NORMALIZED_DIR / "metals.parquet",
        ["date", "metal"]
    ),
    "key_rate": (
        "normalized/key_rate.parquet",
        NORMALIZED_DIR / "key_rate.parquet",
        ["date"]
    ),
    "news_daily": (
        "normalized/news_daily.parquet",
        NORMALIZED_DIR / "news_daily.parquet",
        ["date", "topic"]
    ),
    "calendar": (
        "normalized/calendar.parquet",
        NORMALIZED_DIR / "calendar.parquet",
        ["date"]
    ),
    "sales": (
        "internal/sales.parquet",
        INTERNAL_DIR / "sales.parquet",
        ["date", "city", "category"]
    )
}


def load_tables(connection, storage):

    total_records = 0

    print("\nLOADING DATA FROM OBJECT STORAGE")

    for name, (key, path, keys) in DATASETS.items():

        storage.download_file(key, path)

        connection.execute(
            f"""
            CREATE TABLE {name} AS
            SELECT * FROM read_parquet(?)
            """,
            [str(path)]
        )

        count = connection.execute(
            f"SELECT COUNT(*) FROM {name}"
        ).fetchone()[0]

        key_columns = ", ".join(keys)

        duplicates = connection.execute(
            f"""
            SELECT COUNT(*)
            FROM (
                SELECT {key_columns}
                FROM {name}
                GROUP BY {key_columns}
                HAVING COUNT(*) > 1
            ) AS duplicate_keys
            """
        ).fetchone()[0]

        if duplicates > 0:
            raise ValueError(
                f"Duplicate keys in {name}"
            )

        if count == 0:
            raise ValueError(
                f"Empty dataset: {name}"
            )

        total_records += count

        print(
            f"[OK] {name:<20} "
            f"{count:>6,} rows"
        )

    print(f"\nTotal source records: {total_records:,}")


def validate_report(connection):

    original = connection.execute("""
        SELECT
            COUNT(*),
            SUM(quantity),
            SUM(revenue),
            SUM(total_cost),
            SUM(profit)
        FROM sales
    """).fetchone()

    enriched = connection.execute("""
        SELECT
            COUNT(*),
            SUM(quantity),
            SUM(revenue),
            SUM(total_cost),
            SUM(profit)
        FROM enriched_sales
    """).fetchone()

    if original[0] != enriched[0]:
        raise ValueError(
            "JOIN changed the number of sales records"
        )

    if original[1] != enriched[1]:
        raise ValueError(
            "JOIN changed the quantity of goods"
        )

    for before, after in zip(
        original[2:],
        enriched[2:]
    ):
        if not math.isclose(
            before,
            after,
            rel_tol=0,
            abs_tol=0.01
        ):
            raise ValueError(
                "Financial totals changed after JOIN"
            )

    duplicates = connection.execute("""
        SELECT COUNT(*)
        FROM (
            SELECT date, city, category
            FROM enriched_sales
            GROUP BY date, city, category
            HAVING COUNT(*) > 1
        ) AS duplicate_keys
    """).fetchone()[0]

    if duplicates > 0:
        raise ValueError(
            "Duplicate sales keys after JOIN"
        )

    missing_keys = connection.execute("""
        SELECT COUNT(*)
        FROM sales AS s
        ANTI JOIN enriched_sales AS e
        USING (date, city, category)
    """).fetchone()[0]

    if missing_keys > 0:
        raise ValueError(
            "Sales records lost after JOIN"
        )

    print("\nREPORT VALIDATION")
    print("[OK] Record count preserved")
    print("[OK] Sales keys preserved")
    print("[OK] Units sold preserved")
    print("[OK] Revenue preserved")
    print("[OK] Total cost preserved")
    print("[OK] Gross profit preserved")
    print("[OK] No duplicate keys")

    return original


def print_quality(connection):

    quality = connection.execute("""
        SELECT
            COUNT(*) AS total_records,

            COUNT(*) FILTER (
                WHERE weather_available
            ) AS weather_records,

            COUNT(*) FILTER (
                WHERE air_quality_available
            ) AS air_quality_records,

            COUNT(*) FILTER (
                WHERE finance_available
            ) AS finance_records,

            COUNT(*) FILTER (
                WHERE news_available
            ) AS news_records

        FROM enriched_sales
    """).fetchdf()

    print("\nDATA COMPLETENESS")

    total = int(quality.loc[0, "total_records"])

    for column in quality.columns[1:]:

        count = int(quality.loc[0, column])

        print(
            f"{column:<25} "
            f"{count:>5}/{total} "
            f"({count / total * 100:.2f}%)"
        )

    missing_news = connection.execute("""
        SELECT
            date,
            COUNT(*) AS affected_sales_rows
        FROM enriched_sales
        WHERE NOT news_available
        GROUP BY date
        ORDER BY date
    """).fetchdf()

    print("\nMissing news dates:")

    if missing_news.empty:
        print("None")
    else:
        print(missing_news.to_string(index=False))


def build_report():

    started = time.perf_counter()

    storage = ObjectStorage()

    REPORTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)
    print("MARKETPULSE - ANALYTICAL DATA ENRICHMENT")
    print("=" * 65)

    with duckdb.connect(":memory:") as connection:

        connection.execute("SET threads = 1")
        connection.execute("SET memory_limit = '1GB'")

        print(f"DuckDB version: {duckdb.__version__}")

        load_tables(connection, storage)

        sql_path = (
            BASE_DIR
            / "analytics"
            / "enrichment.sql"
        )

        connection.execute(
            sql_path.read_text(encoding="utf-8")
        )

        print("\n[OK] Daily analytical views created")
        print("[OK] SQL LEFT JOIN completed")

        original = validate_report(connection)

        print_quality(connection)

        report = connection.execute("""
            SELECT *
            FROM enriched_sales
            ORDER BY date, city, category
        """).fetchdf()

        print("\nENRICHED REPORT SUMMARY")

        print(f"Original sales columns: 15")
        print(f"Enriched columns: {len(report.columns)}")
        print(f"Total rows: {len(report):,}")

        print(
            f"Added columns: "
            f"{len(report.columns) - 15}"
        )

        print(f"Units sold: {original[1]:,}")
        print(f"Revenue: {original[2]:,.2f} RUB")
        print(f"Total cost: {original[3]:,.2f} RUB")
        print(f"Gross profit: {original[4]:,.2f} RUB")

        print("\nSample enriched records:")

        columns = [
            "date",
            "city_name",
            "category_name",
            "revenue",
            "temperature_mean",
            "european_aqi_mean",
            "usd_rub",
            "economy_news",
            "news_available"
        ]

        print(
            report[columns]
            .head(5)
            .round(2)
            .to_string(index=False)
        )

        csv_path = REPORTS_DIR / "enriched_sales.csv"
        parquet_path = REPORTS_DIR / "enriched_sales.parquet"
        excel_path = REPORTS_DIR / "enriched_sales.xlsx"

        report["date"] = pd.to_datetime(
            report["date"]
        ).dt.date

        report.to_csv(
            csv_path,
            index=False,
            encoding="utf-8-sig"
        )

        report.to_parquet(
            parquet_path,
            index=False
        )

        report.to_excel(
            excel_path,
            index=False,
            sheet_name="Enriched Sales"
        )

        for path in (
            csv_path,
            parquet_path,
            excel_path
        ):

            storage.upload_file(
                path,
                f"reports/{path.name}"
            )

            print(
                f"[OK] Uploaded {path.name} | "
                f"{path.stat().st_size:,} bytes"
            )

    elapsed = time.perf_counter() - started

    print(f"\nDuration: {elapsed:.2f} seconds")

    print("=" * 65)
    print("ANALYTICAL REPORT COMPLETED")
    print("=" * 65)

    return report


if __name__ == "__main__":
    build_report()
