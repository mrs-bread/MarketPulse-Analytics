import logging

from fastapi import APIRouter, HTTPException
from botocore.exceptions import ClientError

from storage import ObjectStorage


router = APIRouter()
logger = logging.getLogger(__name__)


def read_journal(storage, key):

    try:
        return storage.download_json(key)

    except ClientError as error:

        code = error.response["Error"]["Code"]

        if code in ("NoSuchKey", "404", "NotFound"):
            return None

        raise


def public_journal(data):

    if data is None:
        return None

    fields = [
        "run_id",
        "started_at",
        "finished_at",
        "start_date",
        "end_date",
        "status",
        "duration_seconds",
        "successful_stages",
        "total_stages",
        "failed_stage"
    ]

    result = {
        field: data.get(field)
        for field in fields
    }

    result["stages"] = [
        {
            "code": stage.get("code"),
            "name": stage.get("name"),
            "status": stage.get("status"),
            "duration_seconds": stage.get(
                "duration_seconds"
            ),
            "exit_code": stage.get("exit_code")
        }
        for stage in data.get("stages", [])
    ]

    return result


@router.get("/api/etl/status")
def etl_status():

    try:
        storage = ObjectStorage()

        latest = read_journal(
            storage,
            "logs/etl/latest.json"
        )

        objects = storage.list_objects(
            prefix="logs/etl/"
        )

        keys = sorted(
            [
                item["Key"]
                for item in objects
                if item["Key"].endswith(".json")
                and item["Key"] != "logs/etl/latest.json"
            ],
            reverse=True
        )

        history = []

        for key in keys[:10]:

            journal = read_journal(storage, key)

            if journal is not None:

                entry = public_journal(journal)

                entry.pop("stages", None)

                history.append(entry)

        return {
            "available": latest is not None,
            "latest": public_journal(latest),
            "total_runs": len(keys),
            "history": history
        }

    except Exception as error:

        logger.warning(
            "ETL journal unavailable: %s",
            type(error).__name__
        )

        raise HTTPException(
            status_code=503,
            detail="ETL journal temporarily unavailable"
        )
