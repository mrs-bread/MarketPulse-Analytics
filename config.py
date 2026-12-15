import os
from pathlib import Path
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

RAW_DIR = DATA_DIR / "raw"
NORMALIZED_DIR = DATA_DIR / "normalized"
INTERNAL_DIR = DATA_DIR / "internal"
REPORTS_DIR = DATA_DIR / "reports"

TIMEZONE = "Europe/Moscow"
HISTORY_DAYS = 90

END_DATE = (
    date.fromisoformat(os.environ["MARKETPULSE_END_DATE"])
    if os.environ.get("MARKETPULSE_END_DATE")
    else datetime.now(ZoneInfo(TIMEZONE)).date()
    - timedelta(days=1)
)

START_DATE = END_DATE - timedelta(days=HISTORY_DAYS - 1)

CITIES = {
    "krasnodar": {
        "name": "Краснодар",
        "latitude": 45.0355,
        "longitude": 38.9753
    },
    "moscow": {
        "name": "Москва",
        "latitude": 55.7558,
        "longitude": 37.6176
    },
    "saint_petersburg": {
        "name": "Санкт-Петербург",
        "latitude": 59.9343,
        "longitude": 30.3351
    },
    "rostov_on_don": {
        "name": "Ростов-на-Дону",
        "latitude": 47.2357,
        "longitude": 39.7015
    },
    "kazan": {
        "name": "Казань",
        "latitude": 55.7961,
        "longitude": 49.1064
    }
}
