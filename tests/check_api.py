import requests
import math
import io
import pandas as pd


BASE_URL = "http://127.0.0.1:8000"


def get(path, **params):
    response = requests.get(
        BASE_URL + path,
        params=params,
        timeout=120
    )

    response.raise_for_status()

    return response.json()


print("=" * 65)
print("MARKETPULSE - BACKEND API TEST")
print("=" * 65)

health = get("/health")

assert health["status"] == "ok"

print("[OK] Application health")
print("[OK] Object Storage connection")

metadata = get("/api/metadata")

assert len(metadata["cities"]) == 5
assert len(metadata["categories"]) == 5

print("[OK] Metadata API")

overview = get("/api/overview")
kpi = overview["kpi"]

assert kpi["records"] == 2250
assert kpi["quantity"] == 439781

assert math.isclose(
    kpi["revenue"],
    1030411864.48,
    rel_tol=0,
    abs_tol=0.01
)

print("[OK] Business performance API")

print("\nBUSINESS KPI")

for name, value in kpi.items():
    print(f"{name:<15}: {value}")

moscow = get(
    "/api/overview",
    city="moscow"
)

assert moscow["kpi"]["records"] == 450

print("\n[OK] City filtering")

category = get(
    "/api/overview",
    category="electronics"
)

assert category["kpi"]["records"] == 450

print("[OK] Category filtering")

expected = {
    "weather": 450,
    "air_quality": 450,
    "exchange_rates": 450,
    "metals": 360,
    "key_rate": 90,
    "news_daily": 450
}

print("\nEXTERNAL DATA API")

for dataset, count in expected.items():

    result = get(f"/api/series/{dataset}")

    assert result["count"] == count

    print(
        f"[OK] {dataset:<20} "
        f"{result['count']:>5} records"
    )

hourly = get(
    "/api/series/weather",
    city="kazan",
    resolution="hourly"
)

assert hourly["count"] == 2160

print("[OK] Hourly weather data")

report = get(
    "/api/report",
    page=1,
    page_size=25
)

assert report["total"] == 2250
assert len(report["columns"]) == 85
assert len(report["data"]) == 25

print("\n[OK] Report pagination")
print("[OK] Enriched report structure")

print("\nEXPORT TESTS")

for file_format in ["csv", "xlsx", "parquet"]:

    response = requests.get(
        BASE_URL + "/api/export",
        params={
            "format": file_format,
            "city": "moscow"
        },
        timeout=120
    )

    response.raise_for_status()

    content = io.BytesIO(response.content)

    if file_format == "csv":
        df = pd.read_csv(content)

    elif file_format == "xlsx":
        df = pd.read_excel(content)

    else:
        df = pd.read_parquet(content)

    assert len(df) == 450
    assert len(df.columns) == 85

    print(
        f"[OK] {file_format.upper():<8} "
        f"{len(response.content):,} bytes"
    )

print("\n" + "=" * 65)
print("ALL BACKEND TESTS PASSED")
print("=" * 65)
