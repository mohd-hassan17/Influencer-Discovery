from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import json
import os

import pandas as pd
from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel


router = APIRouter()

OUTPUT_DIR = "outputs"
METRIC_RESTRICTED = "Metric restricted"
DATE_NOT_FOUND = "Date not found"
MAX_VIDEO_COLUMNS = 10

os.makedirs(OUTPUT_DIR, exist_ok=True)


class ExportRequest(BaseModel):
    results: List[dict]
    filename: Optional[str] = "influencer_audit"


def clean_filename(value: Optional[str]) -> str:
    base = value or "influencer_audit"
    cleaned = "".join(char if char.isalnum() or char in ("-", "_") else "_" for char in base)
    return cleaned.strip("_") or "influencer_audit"


def timestamped_filename(base: Optional[str], extension: str) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{clean_filename(base)}_{timestamp}.{extension}"


def video_url_from_id(video_id: Optional[str]) -> str:
    if not video_id:
        return ""
    return f"https://www.youtube.com/watch?v={video_id}"


def first_available(values: List[Any], fallback: str = "") -> str:
    for value in values:
        if value is not None and value != "":
            return str(value)
    return fallback


def normalized_videos(channel: Dict[str, Any]) -> List[Dict[str, Any]]:
    videos = channel.get("recent_videos")
    if videos is None:
        videos = channel.get("recent_uploads", [])
    return videos or []


def flatten_result(channel: dict) -> dict:
    """Convert one nested audit record into a single CSV-friendly row."""
    row = {
        "channel_name": channel.get("channel_name", ""),
        "channel_id": channel.get("channel_id", ""),
        "subscriber_count": first_available(
            [channel.get("subscriber_count"), channel.get("subscribers")],
            METRIC_RESTRICTED,
        ),
        "total_views": first_available([channel.get("total_views")], METRIC_RESTRICTED),
        "channel_url": first_available(
            [
                channel.get("channel_url"),
                f"https://www.youtube.com/channel/{channel.get('channel_id')}"
                if channel.get("channel_id")
                else "",
            ],
            "",
        ),
        "creator_score": channel.get("creator_score", 0),
        "status": channel.get("status", ""),
        "avg_recent_views": first_available(
            [channel.get("avg_recent_views")],
            METRIC_RESTRICTED,
        ),
        "upload_frequency": channel.get("upload_frequency", "0 uploads/month"),
        "last_upload_date": first_available(
            [channel.get("last_upload_date")],
            DATE_NOT_FOUND,
        ),
        "audited_on": datetime.now().strftime("%Y-%m-%d"),
    }

    videos = normalized_videos(channel)
    for index in range(1, MAX_VIDEO_COLUMNS + 1):
        video = videos[index - 1] if index <= len(videos) else {}
        video_id = video.get("video_id")
        row[f"video_{index}_title"] = video.get("title", "")
        row[f"video_{index}_views"] = first_available(
            [video.get("views"), video.get("view_count")],
            METRIC_RESTRICTED,
        )
        row[f"video_{index}_upload_date"] = first_available(
            [video.get("upload_date"), video.get("published_at")],
            DATE_NOT_FOUND,
        )
        row[f"video_{index}_url"] = first_available(
            [video.get("video_url"), video_url_from_id(video_id)],
            "",
        )

    return row


def export_results_to_csv(results: List[dict], filename: Optional[str]) -> Tuple[str, str, int, int]:
    rows = [flatten_result(channel) for channel in results]
    df = pd.DataFrame(rows)

    output_filename = timestamped_filename(filename, "csv")
    filepath = os.path.join(OUTPUT_DIR, output_filename)
    df.to_csv(filepath, index=False)

    return filepath, output_filename, len(df), len(df.columns)


def export_results_to_json(results: List[dict], filename: Optional[str]) -> Tuple[str, str]:
    output_filename = timestamped_filename(filename, "json")
    filepath = os.path.join(OUTPUT_DIR, output_filename)

    with open(filepath, "w", encoding="utf-8") as file:
        json.dump(
            {
                "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "total": len(results),
                "results": results,
            },
            file,
            indent=2,
            ensure_ascii=False,
        )

    return filepath, output_filename


@router.post("/export/csv")
def export_to_csv(req: ExportRequest):
    print(f"Exporting {len(req.results)} creator(s) to CSV...")
    filepath, filename, row_count, column_count = export_results_to_csv(
        req.results,
        req.filename,
    )
    print(f"CSV saved: {filepath} ({row_count} row(s), {column_count} column(s))")

    return FileResponse(path=filepath, media_type="text/csv", filename=filename)


@router.post("/export/json")
def export_to_json(req: ExportRequest):
    print(f"Exporting {len(req.results)} creator(s) to JSON...")
    filepath, filename = export_results_to_json(req.results, req.filename)
    print(f"JSON saved: {filepath}")

    return FileResponse(path=filepath, media_type="application/json", filename=filename)


@router.get("/exports")
def list_exports():
    files = os.listdir(OUTPUT_DIR)
    return {"total": len(files), "files": sorted(files, reverse=True)}
