from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
import pandas as pd
import os
import json
from datetime import datetime

router = APIRouter()

# ─────────────────────────────────────────
# WHERE OUTPUT FILES ARE SAVED
# ─────────────────────────────────────────

OUTPUT_DIR = "outputs"
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ─────────────────────────────────────────
# MODELS
# ─────────────────────────────────────────

class ExportRequest(BaseModel):
    results: List[dict]                          # Pass the audit results here
    filename: Optional[str] = "influencer_audit" # Custom filename (optional)


# ─────────────────────────────────────────
# HELPER — Flatten audit result for CSV
# ─────────────────────────────────────────

def flatten_result(channel: dict) -> dict:
    """
    Convert nested audit result into a flat row for CSV.

    Input (nested):
    {
      "channel_name": "New Tech INDIA",
      "subscribers": "912000",
      "recent_uploads": [
        {"upload_date": "2026-05-12", "title": "..."},
        ...
      ]
    }

    Output (flat row):
    {
      "channel_name": "New Tech INDIA",
      "subscribers": "912000",
      "video_1_date": "2026-05-12",
      "video_1_title": "...",
      ...
    }
    """
    row = {
        "channel_id":    channel.get("channel_id", ""),
        "channel_name":  channel.get("channel_name", ""),
        "country":       channel.get("country", "Not specified"),
        "subscribers":   channel.get("subscribers", "Metric restricted"),
        "total_views":   channel.get("total_views", "Metric restricted"),
        "total_videos":  channel.get("total_videos", "Metric restricted"),
        "status":        channel.get("status", ""),
        "audited_on":    datetime.now().strftime("%Y-%m-%d"),
    }

    # Flatten recent uploads into video_1_date, video_2_date... columns
    uploads = channel.get("recent_uploads", [])
    for i, video in enumerate(uploads, start=1):
        row[f"video_{i}_date"]  = video.get("upload_date", "Date not found")
        row[f"video_{i}_title"] = video.get("title", "")

    # Fill empty slots if fewer than 10 videos found
    for i in range(len(uploads) + 1, 11):
        row[f"video_{i}_date"]  = "Date not found"
        row[f"video_{i}_title"] = ""

    return row


# ─────────────────────────────────────────
# MODULE 4 — EXPORT TO CSV
# ─────────────────────────────────────────

@router.post("/export/csv")
def export_to_csv(req: ExportRequest):
    """
    Takes audit results and exports them to a CSV file.
    Returns the file as a download.
    """

    print(f"\n📊 Exporting {len(req.results)} channels to CSV...")

    # Flatten each result into a row
    rows = []
    for channel in req.results:
        print(f"  Processing: {channel.get('channel_name', channel.get('channel_id'))}")
        row = flatten_result(channel)
        rows.append(row)

    # Create DataFrame and export
    df = pd.DataFrame(rows)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename  = f"{req.filename}_{timestamp}.csv"
    filepath  = os.path.join(OUTPUT_DIR, filename)

    df.to_csv(filepath, index=False)

    print(f"  ✅ CSV saved: {filepath}")
    print(f"  📁 Rows: {len(df)} | Columns: {len(df.columns)}\n")

    return FileResponse(
        path=filepath,
        media_type="text/csv",
        filename=filename
    )


# ─────────────────────────────────────────
# MODULE 4 — EXPORT TO JSON
# ─────────────────────────────────────────

@router.post("/export/json")
def export_to_json(req: ExportRequest):
    """
    Saves audit results as a JSON file and returns download.
    """

    print(f"\n📦 Exporting {len(req.results)} channels to JSON...")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename  = f"{req.filename}_{timestamp}.json"
    filepath  = os.path.join(OUTPUT_DIR, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump({
            "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total":       len(req.results),
            "results":     req.results
        }, f, indent=2, ensure_ascii=False)

    print(f"  ✅ JSON saved: {filepath}\n")

    return FileResponse(
        path=filepath,
        media_type="application/json",
        filename=filename
    )


# ─────────────────────────────────────────
# LIST SAVED EXPORTS
# ─────────────────────────────────────────

@router.get("/exports")
def list_exports():
    """
    List all previously exported files.
    """
    files = os.listdir(OUTPUT_DIR)
    return {
        "total": len(files),
        "files": sorted(files, reverse=True)   # Most recent first
    }
