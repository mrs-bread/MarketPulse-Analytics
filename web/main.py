import io
import json

from datetime import date
from typing import Literal

import pandas as pd

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response

from web.data_service import data_service


app = FastAPI(
    title="MarketPulse Analytics",
    description="Cloud-based external data analytics platform",
    version="1.0.0"
)


def get_data():
    try:
        return data_service.get_data()

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Analytical data is temporarily unavailable"
        )


def records(df):
    return json.loads(
        df.to_json(
            orient="records",
            date_format="iso",
            force_ascii=False
        )
    )


def filter_data(
    df,
    start=None,
    end=None,
    city=None,
    category=None
):

    if start and end and start > end:
        raise HTTPException(
            status_code=400,
            detail="Start date must not exceed end date"
        )

    if start:
        df = df[df["date"] >= start.isoformat()]

    if end:
        df = df[df["date"] <= end.isoformat()]

    if city and "city" in df.columns:
        df = df[df["city"] == city]

    if category and "category" in df.columns:
        df = df[df["category"] == category]

    return df


@app.get("/")
def root():
    return {
        "application": "MarketPulse Analytics",
        "version": "1.0.0",
        "documentation": "/docs",
        "status": "backend ready"
    }


@app.get("/health")
def health():

    data = get_data()

    return {
        "status": (
            "degraded"
            if data_service.stale
            else "ok"
        ),
        "storage": (
            "cached"
            if data_service.stale
            else "available"
        ),
        "datasets": len(data),
        "sales_records": len(data["sales"]),
        "updated_at": data_service.updated_at
    }


@app.get("/api/metadata")
def metadata():

    sales = get_data()["sales"]

    cities = (
        sales[["city", "city_name"]]
        .drop_duplicates()
        .sort_values("city_name")
    )

    categories = (
        sales[["category", "category_name"]]
        .drop_duplicates()
        .sort_values("category_name")
    )

    return {
        "start_date": sales["date"].min(),
        "end_date": sales["date"].max(),
        "cities": records(cities),
        "categories": records(categories),
        "synthetic_sales": True
    }


@app.get("/api/overview")
def overview(
    start: date | None = None,
    end: date | None = None,
    city: str | None = None,
    category: str | None = None
):

    sales = filter_data(
        get_data()["sales"],
        start,
        end,
        city,
        category
    )

    revenue = float(sales["revenue"].sum())
    cost = float(sales["total_cost"].sum())
    profit = float(sales["profit"].sum())

    daily = sales.groupby(
        "date",
        as_index=False
    ).agg(
        revenue=("revenue", "sum"),
        profit=("profit", "sum"),
        quantity=("quantity", "sum")
    )

    by_city = sales.groupby(
        ["city", "city_name"],
        as_index=False
    ).agg(
        revenue=("revenue", "sum"),
        profit=("profit", "sum"),
        quantity=("quantity", "sum")
    )

    by_category = sales.groupby(
        ["category", "category_name"],
        as_index=False
    ).agg(
        revenue=("revenue", "sum"),
        profit=("profit", "sum"),
        quantity=("quantity", "sum")
    )

    by_city = by_city.sort_values(
        "revenue",
        ascending=False
    )

    by_category = by_category.sort_values(
        "revenue",
        ascending=False
    )

    quality = []

    for name, column in {
        "weather": "weather_available",
        "air_quality": "air_quality_available",
        "finance": "finance_available",
        "news": "news_available"
    }.items():

        available = int(sales[column].sum())

        quality.append({
            "source": name,
            "available": available,
            "total": len(sales),
            "percent": (
                round(available / len(sales) * 100, 2)
                if len(sales)
                else None
            )
        })

    return {
        "kpi": {
            "records": len(sales),
            "quantity": int(sales["quantity"].sum()),
            "revenue": round(revenue, 2),
            "total_cost": round(cost, 2),
            "profit": round(profit, 2),
            "margin": (
                round(profit / revenue * 100, 2)
                if revenue else 0
            )
        },
        "daily": records(daily),
        "by_city": records(by_city),
        "by_category": records(by_category),
        "quality": quality,
        "updated_at": data_service.updated_at,
        "stale": data_service.stale
    }


@app.get("/api/series/{dataset}")
def series(
    dataset: Literal[
        "weather",
        "air_quality",
        "exchange_rates",
        "metals",
        "key_rate",
        "news_daily"
    ],
    start: date | None = None,
    end: date | None = None,
    city: str | None = None,
    symbol: str | None = None,
    resolution: Literal["daily", "hourly"] = "daily"
):

    data = get_data()

    name = dataset

    if dataset in ("weather", "air_quality"):
        if resolution == "daily":
            name = dataset + "_daily"

    df = filter_data(
        data[name],
        start=start,
        end=end,
        city=city
    )

    symbol_columns = {
        "exchange_rates": "currency",
        "metals": "metal",
        "news_daily": "topic"
    }

    if symbol and dataset in symbol_columns:

        column = symbol_columns[dataset]

        df = df[df[column] == symbol]

    return {
        "dataset": dataset,
        "count": len(df),
        "columns": df.columns.tolist(),
        "data": records(df)
    }


@app.get("/api/report")
def report(
    start: date | None = None,
    end: date | None = None,
    city: str | None = None,
    category: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100)
):

    sales = filter_data(
        get_data()["sales"],
        start,
        end,
        city,
        category
    )

    total = len(sales)

    offset = (page - 1) * page_size

    page_data = sales.iloc[
        offset:offset + page_size
    ]

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (
            total + page_size - 1
        ) // page_size,
        "columns": sales.columns.tolist(),
        "data": records(page_data)
    }


@app.get("/api/export")
def export_report(
    format: Literal["csv", "xlsx", "parquet"] = "csv",
    start: date | None = None,
    end: date | None = None,
    city: str | None = None,
    category: str | None = None
):

    sales = filter_data(
        get_data()["sales"],
        start,
        end,
        city,
        category
    )

    if format == "csv":

        content = sales.to_csv(
            index=False
        ).encode("utf-8-sig")

        media_type = "text/csv"

    elif format == "xlsx":

        buffer = io.BytesIO()

        sales.to_excel(
            buffer,
            index=False,
            sheet_name="Enriched Sales"
        )

        content = buffer.getvalue()

        media_type = (
            "application/vnd.openxmlformats-"
            "officedocument.spreadsheetml.sheet"
        )

    else:

        buffer = io.BytesIO()

        sales.to_parquet(
            buffer,
            index=False
        )

        content = buffer.getvalue()

        media_type = "application/octet-stream"

    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition":
                f'attachment; filename="marketpulse_report.{format}"'
        }
    )


from web.etl_monitor import router as etl_router

app.include_router(etl_router)
