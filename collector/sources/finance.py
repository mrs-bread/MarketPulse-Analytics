import time
import xml.etree.ElementTree as ET

from datetime import timedelta

import pandas as pd

from botocore.exceptions import ClientError

from config import (
    START_DATE,
    END_DATE,
    RAW_DIR,
    NORMALIZED_DIR
)

from storage import ObjectStorage
from collector.sources.weather import create_session


CBR_URL = "https://www.cbr.ru"

SOAP_URL = (
    CBR_URL + "/DailyInfoWebServ/DailyInfo.asmx"
)

CURRENCIES = {
    "USD": "R01235",
    "EUR": "R01239",
    "CNY": "R01375",
    "GBP": "R01035",
    "JPY": "R01820"
}

METALS = {
    "1": ("XAU", "Золото"),
    "2": ("XAG", "Серебро"),
    "3": ("XPT", "Платина"),
    "4": ("XPD", "Палладий")
}


def parse_number(value):
    return float(
        value.replace(" ", "")
        .replace("\xa0", "")
        .replace(",", ".")
    )


def parse_xml(content):
    root = ET.fromstring(content)

    for element in root.iter():
        element.tag = element.tag.split("}")[-1]

    fault = root.find(".//Fault")

    if fault is not None:
        raise RuntimeError(
            ET.tostring(fault, encoding="unicode")
        )

    if root.tag.lower() == "html":
        raise RuntimeError("Expected XML, received HTML")

    return root


def get_cached_xml(storage, key, fetch, parser):
    try:
        response = storage.client.get_object(
            Bucket=storage.bucket,
            Key=key
        )

        with response["Body"] as body:
            content = body.read()

        origin = "CACHE"

    except ClientError as error:
        code = error.response["Error"]["Code"]

        if code not in ("NoSuchKey", "404", "NotFound"):
            raise

        content = fetch()
        origin = "API"

    root = parse_xml(content)
    records = parser(root)

    if not records:
        raise ValueError(f"No records received: {key}")

    if origin == "API":
        storage.client.put_object(
            Bucket=storage.bucket,
            Key=key,
            Body=content,
            ContentType="application/xml"
        )

    local_path = RAW_DIR / key.removeprefix("raw/")

    local_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    local_path.write_bytes(content)

    print(
        f"[OK] {key.split('/')[-1]} | "
        f"{origin} | {len(records)} raw records"
    )

    return records


def fetch_currency(session, currency_id, start, end):
    response = session.get(
        CBR_URL + "/scripts/XML_dynamic.asp",
        params={
            "date_req1": start.strftime("%d/%m/%Y"),
            "date_req2": end.strftime("%d/%m/%Y"),
            "VAL_NM_RQ": currency_id
        },
        timeout=60
    )

    response.raise_for_status()

    return response.content


def parse_currency(root):
    records = []

    for record in root.findall(".//Record"):
        nominal = int(record.findtext("Nominal"))

        value = parse_number(
            record.findtext("Value")
        )

        records.append({
            "date": pd.to_datetime(
                record.attrib["Date"],
                format="%d.%m.%Y"
            ),
            "nominal": nominal,
            "official_value_rub": value,
            "rate_rub": value / nominal
        })

    return records


def fetch_soap(session, method, start, end):
    body = f"""<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <{method} xmlns="http://web.cbr.ru/">
            <fromDate>{start}T00:00:00</fromDate>
            <ToDate>{end}T23:59:59</ToDate>
        </{method}>
    </soap:Body>
</soap:Envelope>"""

    response = session.post(
        SOAP_URL,
        data=body.encode("utf-8"),
        headers={
            "Content-Type": "text/xml; charset=utf-8",
            "SOAPAction": f'"http://web.cbr.ru/{method}"'
        },
        timeout=60
    )

    response.raise_for_status()

    return response.content


def parse_metals(root):
    records = []

    for record in root.findall(".//DrgMet"):
        code = record.findtext("CodMet")

        if code not in METALS:
            continue

        symbol, name = METALS[code]

        records.append({
            "date": pd.Timestamp(
                record.findtext("DateMet")[:10]
            ),
            "metal": symbol,
            "metal_name": name,
            "price_rub_per_gram": parse_number(
                record.findtext("price")
            )
        })

    return records


def parse_key_rate(root):
    records = []

    for record in root.findall(".//KR"):
        records.append({
            "date": pd.Timestamp(
                record.findtext("DT")[:10]
            ),
            "key_rate": parse_number(
                record.findtext("Rate")
            )
        })

    return records


def make_daily(df, start, end):
    if df.empty:
        raise ValueError("Empty financial series")

    df = df.copy()

    df["date"] = pd.to_datetime(df["date"])

    df = df.sort_values("date")

    df = df.drop_duplicates(
        subset=["date"],
        keep="last"
    )

    df["source_date"] = df["date"]

    df = df.set_index("date")

    calendar = pd.date_range(
        start=min(df.index.min(), pd.Timestamp(start)),
        end=end,
        freq="D"
    )

    df = df.reindex(calendar).ffill()

    df = df.loc[
        pd.Timestamp(start):pd.Timestamp(end)
    ]

    df.index.name = "date"

    df = df.reset_index()

    if df.isna().any().any():
        raise ValueError("Incomplete financial series")

    df["days_since_source"] = (
        df["date"] - df["source_date"]
    ).dt.days

    if df["days_since_source"].max() > 14:
        raise ValueError("Financial series is stale")

    df["is_carried_forward"] = (
        df["date"] != df["source_date"]
    )

    df["date"] = df["date"].dt.date
    df["source_date"] = df["source_date"].dt.date

    df["source"] = "Bank of Russia"

    expected = (end - start).days + 1

    if len(df) != expected:
        raise ValueError("Incorrect number of dates")

    return df


def save_dataset(storage, df, name):
    NORMALIZED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    csv_path = NORMALIZED_DIR / f"{name}.csv"
    parquet_path = NORMALIZED_DIR / f"{name}.parquet"

    df.to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig"
    )

    df.to_parquet(
        parquet_path,
        index=False
    )

    storage.upload_file(
        csv_path,
        f"normalized/{name}.csv"
    )

    storage.upload_file(
        parquet_path,
        f"normalized/{name}.parquet"
    )

    print(f"\n[OK] Dataset: {name}")
    print(f"Records: {len(df)}")
    print(f"Columns: {len(df.columns)}")
    print(f"Missing values: {df.isna().sum().sum()}")
    print(f"CSV size: {csv_path.stat().st_size:,} bytes")
    print(f"Parquet size: {parquet_path.stat().st_size:,} bytes")


def collect_finance(
    start_date=START_DATE,
    end_date=END_DATE
):
    storage = ObjectStorage()

    query_start = start_date - timedelta(days=14)

    period = f"{start_date}_{end_date}"

    started = time.perf_counter()

    print("=" * 65)
    print("MARKETPULSE - FINANCIAL DATA COLLECTION")
    print("=" * 65)

    print(f"Period: {period}")

    with create_session() as session:

        print("\n1. EXCHANGE RATES")

        currency_frames = []

        for currency, currency_id in CURRENCIES.items():
            key = (
                f"raw/currency/{period}/{currency}.xml"
            )

            records = get_cached_xml(
                storage,
                key,
                lambda: fetch_currency(
                    session,
                    currency_id,
                    query_start,
                    end_date
                ),
                parse_currency
            )

            df = make_daily(
                pd.DataFrame(records),
                start_date,
                end_date
            )

            df["currency"] = currency

            currency_frames.append(df)

        currencies = pd.concat(
            currency_frames,
            ignore_index=True
        )

        currencies["nominal"] = (
            currencies["nominal"].astype(int)
        )

        save_dataset(
            storage,
            currencies,
            "exchange_rates"
        )

        print("\nExchange rates statistics:")

        print(
            currencies.groupby("currency")["rate_rub"]
            .agg(["min", "mean", "max"])
            .round(4)
        )

        print("\n2. PRECIOUS METALS")

        records = get_cached_xml(
            storage,
            f"raw/metals/{period}/metals.xml",
            lambda: fetch_soap(
                session,
                "DragMetDynamicXML",
                query_start,
                end_date
            ),
            parse_metals
        )

        raw_metals = pd.DataFrame(records)

        metal_frames = []

        for symbol, name in METALS.values():
            group = raw_metals[
                raw_metals["metal"] == symbol
            ]

            df = make_daily(
                group,
                start_date,
                end_date
            )

            metal_frames.append(df)

        metals = pd.concat(
            metal_frames,
            ignore_index=True
        )

        save_dataset(
            storage,
            metals,
            "metals"
        )

        print("\nPrecious metals statistics:")

        print(
            metals.groupby("metal_name")[
                "price_rub_per_gram"
            ].agg(["min", "mean", "max"]).round(2)
        )

        print("\n3. KEY INTEREST RATE")

        records = get_cached_xml(
            storage,
            f"raw/key_rate/{period}/key_rate.xml",
            lambda: fetch_soap(
                session,
                "KeyRateXML",
                query_start,
                end_date
            ),
            parse_key_rate
        )

        key_rate = make_daily(
            pd.DataFrame(records),
            start_date,
            end_date
        )

        save_dataset(
            storage,
            key_rate,
            "key_rate"
        )

        print("\nKey rate statistics:")

        print(
            key_rate["key_rate"]
            .agg(["min", "mean", "max"])
            .round(2)
        )

        changes = key_rate[
            key_rate["key_rate"].ne(
                key_rate["key_rate"].shift()
            )
        ]

        print("\nKey rate levels and changes:")
        print(
            changes[["date", "key_rate"]]
            .to_string(index=False)
        )

    print("\n" + "=" * 65)
    print("FINANCIAL COLLECTION SUMMARY")
    print("=" * 65)

    print(f"Exchange rates: {len(currencies)}")
    print(f"Precious metals: {len(metals)}")
    print(f"Key rate: {len(key_rate)}")

    total = (
        len(currencies)
        + len(metals)
        + len(key_rate)
    )

    print(f"Total records: {total}")

    elapsed = time.perf_counter() - started

    print(f"Duration: {elapsed:.2f} seconds")

    print("\nFINANCIAL COLLECTION COMPLETED")

    return currencies, metals, key_rate


if __name__ == "__main__":
    collect_finance()
