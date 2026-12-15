import os
import sys
import json
import time
import uuid
import argparse
import subprocess

from datetime import date, datetime, timedelta, timezone

from config import (
    BASE_DIR,
    DATA_DIR,
    END_DATE,
    HISTORY_DAYS
)

from storage import ObjectStorage


STAGES = [
    (
        "weather",
        "Weather data collection",
        "collector.sources.weather"
    ),
    (
        "air_quality",
        "Air quality data collection",
        "collector.sources.air_quality"
    ),
    (
        "finance",
        "Financial data collection",
        "collector.sources.finance"
    ),
    (
        "news",
        "News data collection",
        "collector.sources.news"
    ),
    (
        "internal",
        "Internal data generation",
        "collector.internal_data"
    ),
    (
        "enrichment",
        "Analytical report generation",
        "analytics.build_report"
    )
]


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def execute_stage(code, name, module, env):

    started = time.perf_counter()

    result = {
        "code": code,
        "name": name,
        "module": module,
        "started_at": utc_now(),
        "status": "running"
    }

    print("\n" + "=" * 65, flush=True)
    print(f"STAGE: {name}", flush=True)
    print("=" * 65, flush=True)

    process = subprocess.run(
        [
            sys.executable,
            "-u",
            "-m",
            module
        ],
        cwd=BASE_DIR,
        env=env
    )

    result["exit_code"] = process.returncode

    result["status"] = (
        "success"
        if process.returncode == 0
        else "failed"
    )

    result["finished_at"] = utc_now()

    result["duration_seconds"] = round(
        time.perf_counter() - started,
        3
    )

    print(
        f"\n[{result['status'].upper()}] "
        f"{name}: "
        f"{result['duration_seconds']:.2f} seconds",
        flush=True
    )

    return result


def save_status(status):

    log_dir = DATA_DIR / "logs"

    log_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    content = json.dumps(
        status,
        ensure_ascii=False,
        indent=2
    )

    run_id = status["run_id"]

    local_path = log_dir / f"{run_id}.json"

    local_path.write_text(
        content,
        encoding="utf-8"
    )

    latest_path = log_dir / "latest.json"

    latest_path.write_text(
        content,
        encoding="utf-8"
    )

    storage = ObjectStorage()

    storage.upload_json(
        f"logs/etl/{run_id}.json",
        status
    )

    storage.upload_json(
        "logs/etl/latest.json",
        status
    )

    print("[OK] ETL status uploaded")


def run_pipeline(end_date=END_DATE):

    start_date = end_date - timedelta(
        days=HISTORY_DAYS - 1
    )

    if start_date.year != 2026 or end_date.year != 2026:
        raise ValueError(
            "Production calendar must be updated "
            "before processing dates outside 2026"
        )

    started = time.perf_counter()

    run_id = (
        datetime.now(timezone.utc)
        .strftime("%Y%m%dT%H%M%SZ")
        + "-"
        + uuid.uuid4().hex[:8]
    )

    env = os.environ.copy()

    env["MARKETPULSE_END_DATE"] = end_date.isoformat()

    status = {
        "run_id": run_id,
        "application": "MarketPulse Analytics",
        "started_at": utc_now(),
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "status": "running",
        "stages": []
    }

    print("=" * 65)
    print("MARKETPULSE - ETL PIPELINE")
    print("=" * 65)

    print(f"Run ID: {run_id}")
    print(f"Period: {start_date} - {end_date}")
    print(f"Stages: {len(STAGES)}", flush=True)

    status["status"] = "success"

    try:

        for code, name, module in STAGES:

            result = execute_stage(
                code,
                name,
                module,
                env
            )

            status["stages"].append(result)

            if result["status"] != "success":

                status["status"] = "failed"
                status["failed_stage"] = code

                break

    except KeyboardInterrupt:

        status["status"] = "interrupted"

    except Exception as error:

        status["status"] = "failed"
        status["error_type"] = type(error).__name__

    finally:

        executed = {
            stage["code"]
            for stage in status["stages"]
        }

        for code, name, module in STAGES:

            if code not in executed:

                status["stages"].append({
                    "code": code,
                    "name": name,
                    "module": module,
                    "status": "skipped"
                })

        status["finished_at"] = utc_now()

        status["duration_seconds"] = round(
            time.perf_counter() - started,
            3
        )

        status["successful_stages"] = sum(
            stage["status"] == "success"
            for stage in status["stages"]
        )

        status["total_stages"] = len(STAGES)

        print("\n" + "=" * 65)
        print("ETL PIPELINE SUMMARY")
        print("=" * 65)

        for stage in status["stages"]:

            duration = stage.get(
                "duration_seconds",
                0
            )

            print(
                f"{stage['code']:<15} "
                f"{stage['status'].upper():<12} "
                f"{duration:>8.2f}s"
            )

        print(
            f"\nSuccessful stages: "
            f"{status['successful_stages']}/"
            f"{status['total_stages']}"
        )

        print(
            f"Total duration: "
            f"{status['duration_seconds']:.2f} seconds"
        )

        try:
            save_status(status)

        except Exception as error:

            print(
                "[ERROR] ETL status upload failed: "
                + type(error).__name__
            )

            print("Local ETL journal is retained")

            return 1

    print("\n" + "=" * 65)
    print(f"PIPELINE STATUS: {status['status'].upper()}")
    print("=" * 65)

    return 0 if status["status"] == "success" else 1


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="MarketPulse ETL Pipeline"
    )

    parser.add_argument(
        "--end-date",
        type=date.fromisoformat,
        default=END_DATE
    )

    args = parser.parse_args()

    sys.exit(run_pipeline(args.end_date))
