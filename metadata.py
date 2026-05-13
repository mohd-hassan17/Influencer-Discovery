from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from datetime import datetime
from dotenv import load_dotenv
import time
import os

load_dotenv()
API_KEY = os.getenv("YOUTUBE_API_KEY")

router = APIRouter()

# ─────────────────────────────────────────
# MODELS
# ─────────────────────────────────────────

class AuditRequest(BaseModel):
    channel_ids: List[str]       # List of channel IDs from Module 1
    recent_videos: Optional[int] = 10  # How many recent videos to check (5-10)

class VideoInfo(BaseModel):
    video_id: str
    title: str
    upload_date: str             # YYYY-MM-DD format

class ChannelAudit(BaseModel):
    channel_id: str
    channel_name: str
    subscribers: str             # "Metric restricted" if hidden
    total_views: str             # "Metric restricted" if hidden
    total_videos: str
    country: str
    recent_uploads: List[VideoInfo]
    status: str                  # "success" or "Error: reason"

class AuditResponse(BaseModel):
    total_processed: int
    results: List[ChannelAudit]


# ─────────────────────────────────────────
# HELPER — YouTube client
# ─────────────────────────────────────────

def get_youtube_client():
    if not API_KEY:
        raise HTTPException(
            status_code=500,
            detail="YOUTUBE_API_KEY not found in .env file."
        )
    return build("youtube", "v3", developerKey=API_KEY)


# ─────────────────────────────────────────
# HELPER — Normalize date to YYYY-MM-DD
# ─────────────────────────────────────────

def normalize_date(raw_date: str) -> str:
    """
    Convert YouTube raw timestamp to YYYY-MM-DD
    Input:  "2024-03-15T10:30:00Z"
    Output: "2024-03-15"
    """
    try:
        dt = datetime.strptime(raw_date, "%Y-%m-%dT%H:%M:%SZ")
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return "Date not found"


# ─────────────────────────────────────────
# HELPER — Fetch channel stats
# ─────────────────────────────────────────

def fetch_channel_stats(youtube, channel_id: str) -> dict:
    """
    Fetch subscribers, total views, video count, country
    Uses channels.list() — no media download needed ✅
    """
    response = youtube.channels().list(
        id=channel_id,
        part="snippet,statistics"
    ).execute()

    items = response.get("items", [])
    if not items:
        raise ValueError("Channel not found or has been deleted")

    item = items[0]
    stats = item.get("statistics", {})
    snippet = item.get("snippet", {})

    return {
        "channel_name": snippet.get("title", "Unknown"),
        "country": snippet.get("country", "Not specified"),
        # Some channels hide subscriber count — handle gracefully
        "subscribers": stats.get("subscriberCount", "Metric restricted"),
        "total_views": stats.get("viewCount", "Metric restricted"),
        "total_videos": stats.get("videoCount", "Metric restricted"),
    }


# ─────────────────────────────────────────
# HELPER — Fetch recent video upload dates
# ─────────────────────────────────────────

def fetch_recent_videos(youtube, channel_id: str, max_results: int = 10) -> List[VideoInfo]:
    """
    Fetch the most recent N videos from a channel with their upload dates.
    Uses search.list() with order=date — no media download needed ✅
    """

    # Step 1: Get recent video IDs from the channel
    search_response = youtube.search().list(
        channelId=channel_id,
        type="video",
        part="id,snippet",
        order="date",                # Most recent first
        maxResults=max_results
    ).execute()

    items = search_response.get("items", [])
    if not items:
        return []

    video_ids = [item["id"]["videoId"] for item in items]

    # Step 2: Get upload dates for those videos using videos.list()
    # This is more accurate than search snippet dates
    videos_response = youtube.videos().list(
        id=",".join(video_ids),
        part="snippet"
    ).execute()

    videos = []
    for video in videos_response.get("items", []):
        raw_date = video["snippet"].get("publishedAt", "")
        videos.append(VideoInfo(
            video_id=video["id"],
            title=video["snippet"].get("title", "Unknown title"),
            upload_date=normalize_date(raw_date)
        ))

    return videos


# ─────────────────────────────────────────
# MODULE 2 — AUDIT ENDPOINT
# ─────────────────────────────────────────

@router.post("/audit", response_model=AuditResponse)
def audit_channels(req: AuditRequest):
    """
    For each channel ID, fetch:
    - Subscriber count
    - Total view count
    - Upload dates of recent 5-10 videos

    Includes rate limiting (2s delay) and full error handling.
    """

    youtube = get_youtube_client()
    results = []
    total = len(req.channel_ids)

    print(f"\n🚀 Starting audit for {total} channels...\n")

    for index, channel_id in enumerate(req.channel_ids, start=1):

        print(f"  Processing [{index}/{total}]: {channel_id}")

        try:
            # Fetch channel stats
            stats = fetch_channel_stats(youtube, channel_id)

            # Fetch recent video upload dates
            recent_videos = fetch_recent_videos(
                youtube, channel_id, req.recent_videos
            )

            audit = ChannelAudit(
                channel_id=channel_id,
                channel_name=stats["channel_name"],
                subscribers=stats["subscribers"],
                total_views=stats["total_views"],
                total_videos=stats["total_videos"],
                country=stats["country"],
                recent_uploads=recent_videos,
                status="success"
            )

            print(f"  ✅ Done: {stats['channel_name']} | Subs: {stats['subscribers']} | Videos fetched: {len(recent_videos)}")

        except HttpError as e:
            # YouTube API specific error
            error_msg = f"Error: YouTube API — {e.reason}"
            print(f"  ❌ {channel_id}: {error_msg}")
            audit = ChannelAudit(
                channel_id=channel_id,
                channel_name="Unknown",
                subscribers="Metric restricted",
                total_views="Metric restricted",
                total_videos="Metric restricted",
                country="Not specified",
                recent_uploads=[],
                status=error_msg
            )

        except ValueError as e:
            # Channel not found / deleted
            error_msg = f"Error: {str(e)}"
            print(f"  ❌ {channel_id}: {error_msg}")
            audit = ChannelAudit(
                channel_id=channel_id,
                channel_name="Unknown",
                subscribers="Metric restricted",
                total_views="Metric restricted",
                total_videos="Metric restricted",
                country="Not specified",
                recent_uploads=[],
                status=error_msg
            )

        except Exception as e:
            # Any other unexpected error — don't crash, keep going
            error_msg = f"Error: {str(e)}"
            print(f"  ❌ {channel_id}: {error_msg}")
            audit = ChannelAudit(
                channel_id=channel_id,
                channel_name="Unknown",
                subscribers="Metric restricted",
                total_views="Metric restricted",
                total_videos="Metric restricted",
                country="Not specified",
                recent_uploads=[],
                status=error_msg
            )

        results.append(audit)

        # ✅ Module 3 requirement — 2 second delay between requests
        if index < total:
            print(f"  ⏱️  Waiting 2s before next request...")
            time.sleep(2)

    print(f"\n✅ Audit complete! Processed {len(results)}/{total} channels.\n")

    return AuditResponse(
        total_processed=len(results),
        results=results
    )
