import random
from datetime import date

import pandas as pd

from config import (
    CITIES,
    START_DATE,
    END_DATE,
    INTERNAL_DIR
)

from storage import ObjectStorage
from collector.sources.finance import save_dataset


SEED = 42

CITY_FACTORS = {
    "krasnodar": 1.00,
    "moscow": 2.85,
    "saint_petersburg": 2.10,
    "rostov_on_don": 0.90,
    "kazan": 1.15
}

CATEGORIES = {
    "electronics": {
        "name": "Электроника",
        "quantity": 35,
        "price": 15000,
        "cost_ratio": 0.72,
        "weekend_factor": 1.20
    },
    "clothing": {
        "name": "Одежда",
        "quantity": 75,
        "price": 3500,
        "cost_ratio": 0.52,
        "weekend_factor": 1.30
    },
    "food": {
        "name": "Продукты",
        "quantity": 320,
        "price": 450,
        "cost_ratio": 0.76,
        "weekend_factor": 1.15
    },
    "home": {
        "name": "Товары для дома",
        "quantity": 60,
        "price": 2500,
        "cost_ratio": 0.60,
        "weekend_factor": 1.35
    },
    "sports": {
        "name": "Спортивные товары",
        "quantity": 30,
        "price": 4200,
        "cost_ratio": 0.58,
        "weekend_factor": 1.25
    }
}

MONTH_NAMES = [
    "Январь", "Февраль", "Март",
    "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь",
    "Октябрь", "Ноябрь", "Декабрь"
]

DAY_NAMES = [
    "Понедельник",
    "Вторник",
    "Среда",
    "Четверг",
    "Пятница",
    "Суббота",
    "Воскресенье"
]

HOLIDAYS = {
    **{
        date(2026, 1, day): "Новогодние каникулы"
        for day in range(1, 9)
    },
    date(2026, 1, 7): "Рождество Христово",
    date(2026, 2, 23): "День защитника Отечества",
    date(2026, 3, 8): "Международный женский день",
    date(2026, 5, 1): "Праздник Весны и Труда",
    date(2026, 5, 9): "День Победы",
    date(2026, 6, 12): "День России",
    date(2026, 11, 4): "День народного единства"
}

TRANSFERRED_DAYS_OFF = {
    date(2026, 1, 9),
    date(2026, 3, 9),
    date(2026, 5, 11),
    date(2026, 12, 31)
}

SHORTENED_DAYS = {
    date(2026, 4, 30),
    date(2026, 5, 8),
    date(2026, 6, 11),
    date(2026, 11, 3)
}


def get_season(month):
    if month in (12, 1, 2):
        return "Зима"

    if month in (3, 4, 5):
        return "Весна"

    if month in (6, 7, 8):
        return "Лето"

    return "Осень"


def generate_calendar(start_date, end_date):
    records = []

    for timestamp in pd.date_range(
        start_date,
        end_date,
        freq="D"
    ):
        day = timestamp.date()

        if day.year != 2026:
            raise ValueError(
                "Production calendar is configured for 2026"
            )

        is_weekend = day.weekday() >= 5
        is_holiday = day in HOLIDAYS

        is_workday = not (
            is_weekend
            or is_holiday
            or day in TRANSFERRED_DAYS_OFF
        )

        records.append({
            "date": day,
            "year": day.year,
            "month": day.month,
            "month_name": MONTH_NAMES[day.month - 1],
            "quarter": (day.month - 1) // 3 + 1,
            "week": day.isocalendar().week,
            "day_of_week": day.isoweekday(),
            "day_name": DAY_NAMES[day.weekday()],
            "is_weekend": is_weekend,
            "is_holiday": is_holiday,
            "is_workday": is_workday,
            "is_shortened": day in SHORTENED_DAYS,
            "holiday_name": HOLIDAYS.get(day, ""),
            "season": get_season(day.month)
        })

    return pd.DataFrame(records)


def seasonal_factor(category, month):
    if category == "electronics":
        return {11: 1.25, 12: 1.40}.get(month, 1.0)

    if category == "clothing":
        return {9: 1.15, 10: 1.25, 12: 1.15}.get(
            month, 1.0
        )

    if category == "food":
        return 1.15 if month == 12 else 1.0

    if category == "home":
        return {10: 1.10, 11: 1.15, 12: 1.25}.get(
            month, 1.0
        )

    if category == "sports":
        return {9: 1.20, 10: 1.05, 12: 0.90}.get(
            month, 1.0
        )

    return 1.0


def generate_sales(calendar):
    records = []

    for day_info in calendar.to_dict("records"):
        day = day_info["date"]

        for city_code, city in CITIES.items():

            for category_code, category in CATEGORIES.items():

                rng = random.Random(
                    f"{SEED}:{day}:{city_code}:{category_code}"
                )

                city_factor = CITY_FACTORS[city_code]

                season_factor = seasonal_factor(
                    category_code,
                    day.month
                )

                weekend_factor = (
                    category["weekend_factor"]
                    if day_info["is_weekend"]
                    else 1.0
                )

                holiday_factor = (
                    1.10
                    if day_info["is_holiday"]
                    else 1.0
                )

                discount = rng.choices(
                    [0, 5, 10, 15, 20],
                    weights=[55, 15, 15, 10, 5]
                )[0]

                promotion_factor = 1 + discount / 100

                demand = (
                    category["quantity"]
                    * city_factor
                    * season_factor
                    * weekend_factor
                    * holiday_factor
                    * promotion_factor
                    * rng.uniform(0.80, 1.20)
                )

                quantity = max(1, round(demand))

                unit_price = round(
                    category["price"]
                    * rng.uniform(0.95, 1.05),
                    2
                )

                unit_cost = round(
                    unit_price * category["cost_ratio"],
                    2
                )

                average_sale_price = round(
                    unit_price * (1 - discount / 100),
                    2
                )

                revenue = round(
                    quantity * average_sale_price,
                    2
                )

                total_cost = round(
                    quantity * unit_cost,
                    2
                )

                profit = round(
                    revenue - total_cost,
                    2
                )

                margin = round(
                    profit / revenue * 100,
                    2
                )

                records.append({
                    "date": day,
                    "city": city_code,
                    "city_name": city["name"],
                    "category": category_code,
                    "category_name": category["name"],
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "discount_percent": discount,
                    "average_sale_price": average_sale_price,
                    "unit_cost": unit_cost,
                    "revenue": revenue,
                    "total_cost": total_cost,
                    "profit": profit,
                    "margin_percent": margin,
                    "is_synthetic": True
                })

    return pd.DataFrame(records)


def validate_data(calendar, sales, start_date, end_date):
    expected_days = (end_date - start_date).days + 1

    expected_sales = (
        expected_days
        * len(CITIES)
        * len(CATEGORIES)
    )

    assert len(calendar) == expected_days
    assert len(sales) == expected_sales

    assert not calendar["date"].duplicated().any()

    assert not sales.duplicated(
        subset=["date", "city", "category"]
    ).any()

    assert sales.isna().sum().sum() == 0
    assert calendar.isna().sum().sum() == 0

    assert (sales["quantity"] > 0).all()
    assert (sales["revenue"] > 0).all()
    assert (sales["total_cost"] > 0).all()

    difference = (
        sales["revenue"]
        - sales["total_cost"]
        - sales["profit"]
    ).abs()

    assert (difference < 0.01).all()

    print("[OK] Record counts validated")
    print("[OK] No duplicate keys")
    print("[OK] No missing values")
    print("[OK] Financial calculations validated")


def generate_internal_data(
    start_date=START_DATE,
    end_date=END_DATE
):
    storage = ObjectStorage()

    print("=" * 65)
    print("MARKETPULSE - INTERNAL DATA GENERATION")
    print("=" * 65)

    print(f"Period: {start_date} - {end_date}")
    print(f"Cities: {len(CITIES)}")
    print(f"Categories: {len(CATEGORIES)}")

    calendar = generate_calendar(
        start_date,
        end_date
    )

    sales = generate_sales(calendar)

    print("\nDATA VALIDATION")

    validate_data(
        calendar,
        sales,
        start_date,
        end_date
    )

    INTERNAL_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    csv_path = INTERNAL_DIR / "sales.csv"
    parquet_path = INTERNAL_DIR / "sales.parquet"

    sales.to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig"
    )

    sales.to_parquet(
        parquet_path,
        index=False
    )

    storage.upload_file(
        csv_path,
        "internal/sales.csv"
    )

    storage.upload_file(
        parquet_path,
        "internal/sales.parquet"
    )

    save_dataset(
        storage,
        calendar,
        "calendar"
    )

    print("\n" + "=" * 65)
    print("INTERNAL DATA SUMMARY")
    print("=" * 65)

    print(f"Calendar records: {len(calendar)}")
    print(f"Sales records: {len(sales)}")
    print(f"Workdays: {calendar['is_workday'].sum()}")
    print(f"Weekends: {calendar['is_weekend'].sum()}")
    print(f"Holidays: {calendar['is_holiday'].sum()}")

    print("\nBUSINESS PERFORMANCE")

    print(f"Units sold: {sales['quantity'].sum():,}")
    print(f"Revenue: {sales['revenue'].sum():,.2f} RUB")
    print(f"Total cost: {sales['total_cost'].sum():,.2f} RUB")
    print(f"Gross profit: {sales['profit'].sum():,.2f} RUB")

    margin = (
        sales["profit"].sum()
        / sales["revenue"].sum()
        * 100
    )

    print(f"Gross margin: {margin:.2f}%")

    print("\nSales by city:")

    print(
        sales.groupby("city_name")[
            ["quantity", "revenue", "profit"]
        ].sum().round(2)
    )

    print("\nSales by category:")

    print(
        sales.groupby("category_name")[
            ["quantity", "revenue", "profit"]
        ].sum().round(2)
    )

    print("\nCalendar holidays:")

    print(
        calendar.loc[
            calendar["is_holiday"],
            ["date", "holiday_name"]
        ].to_string(index=False)
    )

    print("\n[OK] Internal sales uploaded")
    print("[OK] Calendar uploaded")

    print("\nINTERNAL DATA GENERATION COMPLETED")

    return calendar, sales


if __name__ == "__main__":
    generate_internal_data()
