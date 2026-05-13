from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from dotenv import load_dotenv
from metadata import router as metadata_router, AuditRequest, audit_channels
from export import router as export_router, flatten_result
import pandas as pd
import os
from datetime import datetime

# Load API key from .env file
load_dotenv()
API_KEY = os.getenv("YOUTUBE_API_KEY")

app = FastAPI(
    title="Influencer Discovery Engine",
    description="Find and audit YouTube influencers by niche and region",
    version="1.0.0"
)

# Allow frontend (Next.js) to talk to this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Module 2 routes
app.include_router(metadata_router, tags=["Module 2 — Metadata & Audit"])

# Register Module 3+4 routes
app.include_router(export_router, tags=["Module 3+4 — Export & Output"])

# ─────────────────────────────────────────
# MODELS
# ─────────────────────────────────────────

class SearchRequest(BaseModel):
    keyword: str               # e.g. "Tech", "Finance", "Lifestyle"
    region: Optional[str] = "IN"        # e.g. "IN", "US", "GB"
    language: Optional[str] = "en"      # e.g. "en", "hi"
    max_results: Optional[int] = 10     # max 50 per YouTube API rules

class ChannelResult(BaseModel):
    channel_id: str
    channel_title: str
    description: str
    thumbnail: str

class SearchResponse(BaseModel):
    keyword: str
    region: str
    total_found: int
    channels: List[ChannelResult]


# ─────────────────────────────────────────
# HELPER — Build YouTube client
# ─────────────────────────────────────────

def get_youtube_client():
    if not API_KEY:
        raise HTTPException(
            status_code=500,
            detail="YOUTUBE_API_KEY not found. Please add it to your .env file."
        )
    return build("youtube", "v3", developerKey=API_KEY)


# ─────────────────────────────────────────
# ROOT
# ─────────────────────────────────────────

@app.get("/")
def root():
    return {
        "message": "Influencer Discovery Engine is running 🚀",
        "docs": "/docs",
        "endpoints": {
            "Module 1 — Search":          "POST /search",
            "Module 1 — IDs only":        "POST /search/ids",
            "Module 2 — Audit":           "POST /audit",
            "⭐ Full Pipeline — CSV":     "POST /pipeline/csv  ← USE THIS",
            "Module 4 — CSV Export":      "POST /export/csv",
            "Module 4 — JSON Export":     "POST /export/json",
            "Module 4 — List files":      "GET  /exports",
            "Health":                     "GET  /health"
        }
    }


# ─────────────────────────────────────────
# ⭐ FULL PIPELINE — Search → Audit → CSV
# One endpoint that does everything
# ─────────────────────────────────────────

class PipelineRequest(BaseModel):
    keyword: str
    region: Optional[str] = "IN"
    language: Optional[str] = "en"
    max_results: Optional[int] = 5
    recent_videos: Optional[int] = 10
    filename: Optional[str] = "influencer_audit"

@app.post("/pipeline/csv")
def full_pipeline(req: PipelineRequest):
    """
    ⭐ ONE CALL DOES EVERYTHING:
    1. Search YouTube channels by keyword + region
    2. Fetch full metadata + recent video dates for each channel
    3. Export everything to a CSV and download it

    No manual copy-pasting needed!
    """

    print(f"\n{'='*50}")
    print(f"🚀 FULL PIPELINE STARTED")
    print(f"   Keyword: {req.keyword} | Region: {req.region} | Channels: {req.max_results}")
    print(f"{'='*50}\n")

    # ── STEP 1: Search channels ──────────────────────
    print("📡 STEP 1: Searching channels...")
    search_req = SearchRequest(
        keyword=req.keyword,
        region=req.region,
        language=req.language,
        max_results=req.max_results
    )
    search_result = search_channels(search_req)
    channel_ids = [ch.channel_id for ch in search_result.channels]

    if not channel_ids:
        raise HTTPException(status_code=404, detail="No channels found for this keyword/region.")

    print(f"   ✅ Found {len(channel_ids)} channels\n")

    # ── STEP 2: Audit each channel ───────────────────
    print("🔍 STEP 2: Auditing channels (this takes ~2s per channel)...")
    audit_req = AuditRequest(
        channel_ids=channel_ids,
        recent_videos=req.recent_videos
    )
    audit_result = audit_channels(audit_req)

    print(f"   ✅ Audited {audit_result.total_processed} channels\n")

    # ── STEP 3: Export to CSV ────────────────────────
    print("📊 STEP 3: Exporting to CSV...")
    results_as_dicts = [r.dict() for r in audit_result.results]
    rows = [flatten_result(r) for r in results_as_dicts]

    df = pd.DataFrame(rows)

    os.makedirs("outputs", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename  = f"{req.filename}_{timestamp}.csv"
    filepath  = os.path.join("outputs", filename)
    df.to_csv(filepath, index=False)

    print(f"   ✅ CSV saved: {filepath}")
    print(f"   📁 {len(df)} channels × {len(df.columns)} columns")
    print(f"\n{'='*50}")
    print(f"✅ PIPELINE COMPLETE!")
    print(f"{'='*50}\n")

    return FileResponse(
        path=filepath,
        media_type="text/csv",
        filename=filename
    )


# ─────────────────────────────────────────
# HEALTH CHECK
# ─────────────────────────────────────────

@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "api_key_loaded": bool(API_KEY),
        "api_key_preview": f"{API_KEY[:6]}..." if API_KEY else "NOT FOUND"
    }


# ─────────────────────────────────────────
# MODULE 1 — SEARCH CHANNELS
# ─────────────────────────────────────────

@app.post("/search", response_model=SearchResponse)
def search_channels(req: SearchRequest):
    """
    Find YouTube channels based on keyword and region.
    
    - keyword: Niche to search (e.g. "Tech India", "Finance", "Lifestyle")
    - region: Country code (e.g. "IN" for India, "US" for USA)
    - language: Language code (e.g. "en", "hi")
    - max_results: How many channels to return (default 10, max 50)
    """

    print(f"\n🔍 Searching: keyword='{req.keyword}' | region='{req.region}' | language='{req.language}'")

    youtube = get_youtube_client()

    try:
        # Call YouTube search API
        # type=channel means we only get channels, not videos
        response = youtube.search().list(
            q=req.keyword,
            type="channel",
            part="snippet",
            maxResults=req.max_results,
            regionCode=req.region,
            relevanceLanguage=req.language,
        ).execute()

    except HttpError as e:
        raise HTTPException(
            status_code=400,
            detail=f"YouTube API error: {e.reason}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected error: {str(e)}"
        )

    # Parse results
    channels = []
    items = response.get("items", [])

    for item in items:
        channel_id = item["id"]["channelId"]
        snippet = item["snippet"]

        channel = ChannelResult(
            channel_id=channel_id,
            channel_title=snippet.get("channelTitle", "Unknown"),
            description=snippet.get("description", "No description available"),
            thumbnail=snippet.get("thumbnails", {}).get("default", {}).get("url", ""),
        )
        channels.append(channel)
        print(f"  ✅ Found: {channel.channel_title} ({channel_id})")

    print(f"\n📊 Total channels found: {len(channels)}\n")

    return SearchResponse(
        keyword=req.keyword,
        region=req.region,
        total_found=len(channels),
        channels=channels
    )


# ─────────────────────────────────────────
# GET CHANNEL IDs ONLY (for batch processing)
# ─────────────────────────────────────────

@app.post("/search/ids")
def get_channel_ids(req: SearchRequest):
    """
    Returns only channel IDs — useful for feeding into Module 2 batch processing.
    """
    result = search_channels(req)
    ids = [ch.channel_id for ch in result.channels]
    
    return {
        "keyword": req.keyword,
        "region": req.region,
        "channel_ids": ids,
        "count": len(ids)
    }