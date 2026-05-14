from typing import List, Optional
import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from googleapiclient.errors import HttpError
from pydantic import BaseModel

from app.export import export_results_to_csv, router as export_router
from app.metadata import (
    AuditSearchRequest,
    candidate_search_limit,
    clamp_max_results,
    describe_http_error,
    discover_channel_ids,
    get_youtube_client,
    rank_search_candidates,
    router as metadata_router,
    run_keyword_audit,
)


load_dotenv()
API_KEY = os.getenv("YOUTUBE_API_KEY")

app = FastAPI(
    title="Influencer Discovery Engine",
    description="Find and audit YouTube influencers by niche and region",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(metadata_router, tags=["Metadata & Audit"])
app.include_router(export_router, tags=["Export"])


class SearchRequest(BaseModel):
    keyword: str
    region: Optional[str] = "IN"
    language: Optional[str] = "en"
    max_results: Optional[int] = 10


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


class PipelineRequest(BaseModel):
    keyword: str
    region: Optional[str] = "IN"
    language: Optional[str] = "en"
    max_results: Optional[int] = 5
    recent_videos: Optional[int] = 10
    filename: Optional[str] = "influencer_audit"


def pydantic_to_dict(model):
    if hasattr(model, "model_dump"):
        return model.model_dump()
    return model.dict()


@app.get("/")
def root():
    return {
        "message": "Influencer Discovery Engine is running",
        "docs": "/docs",
        "endpoints": {
            "search": "POST /search",
            "search_ids": "POST /search/ids",
            "audit": "POST /audit",
            "audit_ids": "POST /audit/ids",
            "pipeline_csv": "POST /pipeline/csv",
            "export_csv": "POST /export/csv",
            "export_json": "POST /export/json",
            "exports": "GET /exports",
            "health": "GET /health",
        },
    }


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "api_key_loaded": bool(API_KEY),
        "api_key_preview": f"{API_KEY[:6]}..." if API_KEY else "NOT FOUND",
    }


@app.post("/search", response_model=SearchResponse)
def search_channels(req: SearchRequest):
    print(
        f"Searching: keyword='{req.keyword}' | region='{req.region}' | "
        f"language='{req.language}'"
    )

    youtube = get_youtube_client()

    try:
        channel_ids = discover_channel_ids(
            youtube,
            keyword=req.keyword,
            region=req.region,
            language=req.language,
            max_results=candidate_search_limit(req.max_results),
        )
        ranked_items = rank_search_candidates(
            youtube,
            channel_ids,
            keyword=req.keyword,
            max_results=clamp_max_results(req.max_results),
        )
    except HttpError as error:
        raise HTTPException(
            status_code=400,
            detail=f"YouTube API error: {describe_http_error(error)}",
        ) from error
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {error}") from error

    channels: List[ChannelResult] = []
    for item in ranked_items:
        channel_id = item.get("id")
        snippet = item.get("snippet", {})
        if not channel_id:
            continue

        channel = ChannelResult(
            channel_id=channel_id,
            channel_title=snippet.get("channelTitle", "Unknown"),
            description=snippet.get("description", "No description available"),
            thumbnail=snippet.get("thumbnails", {}).get("default", {}).get("url", ""),
        )
        channels.append(channel)
        print(f"Found: {channel.channel_title} ({channel_id})")

    print(f"Total channels found: {len(channels)}")

    return SearchResponse(
        keyword=req.keyword,
        region=req.region or "",
        total_found=len(channels),
        channels=channels,
    )


@app.post("/search/ids")
def get_channel_ids(req: SearchRequest):
    result = search_channels(req)
    ids = [channel.channel_id for channel in result.channels]

    return {
        "keyword": req.keyword,
        "region": req.region,
        "channel_ids": ids,
        "count": len(ids),
    }


@app.post("/pipeline/csv")
def full_pipeline(req: PipelineRequest):
    print("=" * 50)
    print("FULL PIPELINE STARTED")
    print(f"Keyword: {req.keyword} | Region: {req.region} | Channels: {req.max_results}")
    print("=" * 50)

    print("STEP 1: Searching and auditing ranked creators...")
    audit_results = run_keyword_audit(
        AuditSearchRequest(
            keyword=req.keyword,
            region=req.region,
            language=req.language,
            max_results=req.max_results,
            recent_videos=req.recent_videos,
        )
    )

    if not audit_results:
        raise HTTPException(status_code=404, detail="No qualified active creators found.")

    print(f"Qualified creators: {len(audit_results)}")
    print("STEP 2: Exporting to CSV...")
    results_as_dicts = [pydantic_to_dict(result) for result in audit_results]
    filepath, filename, row_count, column_count = export_results_to_csv(
        results_as_dicts,
        req.filename,
    )

    print(f"CSV saved: {filepath}")
    print(f"{row_count} row(s) x {column_count} column(s)")
    print("PIPELINE COMPLETE")

    return FileResponse(path=filepath, media_type="text/csv", filename=filename)
