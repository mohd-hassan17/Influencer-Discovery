from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union
import math
import os
import re
import threading
import time

from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from pydantic import BaseModel


load_dotenv()

API_KEY = os.getenv("YOUTUBE_API_KEY")
REQUEST_DELAY_SECONDS = 2
METRIC_RESTRICTED = "Metric restricted"
DATE_NOT_FOUND = "Date not found"
MIN_SUBSCRIBERS_DEFAULT = 10_000
MIN_TOTAL_VIEWS_DEFAULT = 100_000
ACTIVE_WITHIN_DAYS_DEFAULT = 90

router = APIRouter()

_request_lock = threading.Lock()
_last_request_at = 0.0


class AuditSearchRequest(BaseModel):
    keyword: str
    region: Optional[str] = "IN"
    language: Optional[str] = "en"
    max_results: Optional[int] = 5
    recent_videos: Optional[int] = 10
    min_subscribers: Optional[int] = MIN_SUBSCRIBERS_DEFAULT
    min_total_views: Optional[int] = MIN_TOTAL_VIEWS_DEFAULT
    active_within_days: Optional[int] = ACTIVE_WITHIN_DAYS_DEFAULT


class AuditRequest(BaseModel):
    channel_ids: List[str]
    recent_videos: Optional[int] = 10


class RecentVideo(BaseModel):
    title: str
    views: str
    upload_date: str
    video_url: str


class CreatorAudit(BaseModel):
    channel_name: str
    channel_id: str
    subscriber_count: str
    total_views: str
    channel_url: str
    recent_videos: List[RecentVideo]
    creator_score: int
    status: str
    avg_recent_views: Union[int, str]
    upload_frequency: str
    last_upload_date: str


class AuditResponse(BaseModel):
    total_processed: int
    results: List[CreatorAudit]


def get_youtube_client() -> Any:
    if not API_KEY:
        raise HTTPException(
            status_code=500,
            detail="YOUTUBE_API_KEY not found. Please add it to your .env file.",
        )
    return build("youtube", "v3", developerKey=API_KEY, cache_discovery=False)


def execute_youtube_request(request: Any, action: str) -> Dict[str, Any]:
    """Execute one YouTube API request with a process-wide 2 second delay."""
    global _last_request_at

    with _request_lock:
        elapsed = time.monotonic() - _last_request_at
        if _last_request_at and elapsed < REQUEST_DELAY_SECONDS:
            wait_time = REQUEST_DELAY_SECONDS - elapsed
            print(f"Waiting {wait_time:.1f}s before {action}...")
            time.sleep(wait_time)

        try:
            response = request.execute()
            return response
        finally:
            _last_request_at = time.monotonic()


def describe_http_error(error: HttpError) -> str:
    return getattr(error, "reason", None) or str(error)


def clamp_max_results(value: Optional[int]) -> int:
    if value is None:
        return 5
    return max(1, min(int(value), 50))


def clamp_recent_video_count(value: Optional[int]) -> int:
    if value is None:
        return 10
    return max(5, min(int(value), 10))


def candidate_search_limit(value: Optional[int]) -> int:
    requested = clamp_max_results(value)
    return min(50, max(requested * 4, requested + 10))


def metric_or_restricted(value: Optional[Any]) -> str:
    if value is None or value == "":
        return METRIC_RESTRICTED
    return str(value)


def safe_int(value: Optional[Any]) -> Optional[int]:
    if value is None or value == "":
        return None
    try:
        return int(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def normalize_date(raw_date: Optional[str]) -> str:
    if not raw_date:
        return DATE_NOT_FOUND

    try:
        normalized = raw_date.replace("Z", "+00:00")
        return datetime.fromisoformat(normalized).strftime("%Y-%m-%d")
    except ValueError:
        return DATE_NOT_FOUND


def parse_normalized_date(value: str) -> Optional[date]:
    if not value or value == DATE_NOT_FOUND:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def channel_url(channel_id: str) -> str:
    return f"https://www.youtube.com/channel/{channel_id}"


def video_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def chunks(values: List[str], size: int) -> Iterable[List[str]]:
    for index in range(0, len(values), size):
        yield values[index : index + size]


def keyword_terms(keyword: Optional[str]) -> List[str]:
    if not keyword:
        return []

    stopwords = {
        "a",
        "an",
        "and",
        "best",
        "channel",
        "channels",
        "creator",
        "creators",
        "for",
        "india",
        "indian",
        "in",
        "official",
        "the",
        "to",
        "top",
        "youtube",
        "youtuber",
        "youtubers",
    }
    terms = re.findall(r"[a-z0-9]+", keyword.lower())
    meaningful = [term for term in terms if len(term) > 1 and term not in stopwords]
    return meaningful or [term for term in terms if len(term) > 1]


def text_contains_term(text: str, term: str) -> bool:
    return term in text.lower()


def keyword_relevance_score(keyword: Optional[str], title: str, description: str) -> int:
    terms = keyword_terms(keyword)
    if not terms:
        return 12

    title_text = title.lower()
    description_text = description.lower()
    title_matches = sum(1 for term in terms if text_contains_term(title_text, term))
    description_matches = sum(1 for term in terms if text_contains_term(description_text, term))

    title_score = (title_matches / len(terms)) * 14
    description_score = (description_matches / len(terms)) * 6
    phrase = (keyword or "").lower().strip()
    phrase_bonus = 0
    if phrase and phrase in title_text:
        phrase_bonus += 3
    if phrase and phrase in description_text:
        phrase_bonus += 2

    return min(20, round(title_score + description_score + phrase_bonus))


def looks_like_company_channel(title: str, description: str) -> bool:
    combined = f"{title} {description}".lower()
    title_text = title.lower()
    business_terms = [
        "academy",
        "agency",
        "company",
        "corporation",
        "dealer",
        "exporter",
        "institute",
        "llp",
        "manufacturer",
        "private limited",
        "pvt",
        "real estate",
        "recruitment",
        "services",
        "shop",
        "solutions",
        "store",
        "supplier",
        "wholesale",
    ]
    product_terms = [
        "machine",
        "machinery",
        "product page",
        "products",
        "repair service",
        "sales",
        "software company",
    ]

    if any(title_text.endswith(f" {suffix}") for suffix in ("ltd", "llp", "pvt ltd")):
        return True

    business_hits = sum(1 for term in business_terms if term in combined)
    product_hits = sum(1 for term in product_terms if term in combined)
    return business_hits >= 2 or product_hits >= 2


def metadata_quality(
    channel_item: Dict[str, Any],
    keyword: Optional[str],
    min_subscribers: int,
    min_total_views: int,
) -> Dict[str, Any]:
    snippet = channel_item.get("snippet", {})
    statistics = channel_item.get("statistics", {})
    title = snippet.get("title", "Unknown")
    description = snippet.get("description", "")
    subscribers = safe_int(statistics.get("subscriberCount"))
    total_views = safe_int(statistics.get("viewCount"))
    relevance = keyword_relevance_score(keyword, title, description)
    company_like = looks_like_company_channel(title, description)

    reasons: List[str] = []
    if subscribers is None or subscribers < min_subscribers:
        reasons.append("below minimum subscribers")
    if total_views is None or total_views < min_total_views:
        reasons.append("below minimum total views")
    if relevance < 5:
        reasons.append("weak keyword relevance")
    if company_like:
        reasons.append("company/product-style channel")

    cheap_score = calculate_metadata_score(subscribers, total_views, relevance, company_like)
    return {
        "passes": not reasons,
        "reasons": reasons,
        "score": cheap_score,
        "keyword_relevance": relevance,
        "company_like": company_like,
        "subscribers": subscribers,
        "total_views": total_views,
    }


def calculate_metadata_score(
    subscribers: Optional[int],
    total_views: Optional[int],
    relevance: int,
    company_like: bool,
) -> int:
    score = score_subscribers(subscribers) + score_total_views(total_views) + relevance
    if company_like:
        score -= 20
    return max(0, min(65, score))


def score_subscribers(value: Optional[int]) -> int:
    if not value or value <= 0:
        return 0
    if value >= 1_000_000:
        return 25
    if value >= 500_000:
        return 23
    if value >= 100_000:
        return 19
    if value >= 50_000:
        return 16
    if value >= 10_000:
        return 12
    return min(10, round(math.log10(value + 1) * 2))


def score_total_views(value: Optional[int]) -> int:
    if not value or value <= 0:
        return 0
    if value >= 100_000_000:
        return 20
    if value >= 10_000_000:
        return 17
    if value >= 1_000_000:
        return 13
    if value >= 100_000:
        return 9
    return min(8, round(math.log10(value + 1)))


def fallback_creator(channel_id: str) -> CreatorAudit:
    return CreatorAudit(
        channel_name="Unknown",
        channel_id=channel_id,
        subscriber_count=METRIC_RESTRICTED,
        total_views=METRIC_RESTRICTED,
        channel_url=channel_url(channel_id),
        recent_videos=[],
        creator_score=0,
        status="inactive",
        avg_recent_views=METRIC_RESTRICTED,
        upload_frequency="0 uploads/month",
        last_upload_date=DATE_NOT_FOUND,
    )


def discover_channel_ids(
    youtube: Any,
    keyword: str,
    region: Optional[str],
    language: Optional[str],
    max_results: Optional[int],
) -> List[str]:
    result_count = clamp_max_results(max_results)
    print(
        f"Searching creators: keyword='{keyword}' | region='{region}' | "
        f"language='{language}' | max_results={result_count}"
    )

    response = execute_youtube_request(
        youtube.search().list(
            q=keyword,
            type="channel",
            part="snippet",
            maxResults=result_count,
            regionCode=region,
            relevanceLanguage=language,
        ),
        "creator search",
    )

    channel_ids: List[str] = []
    seen = set()
    for item in response.get("items", []):
        channel_id = item.get("id", {}).get("channelId")
        channel_title = item.get("snippet", {}).get("channelTitle", "Unknown")
        if channel_id and channel_id not in seen:
            channel_ids.append(channel_id)
            seen.add(channel_id)
            print(f"Found creator candidate: {channel_title} ({channel_id})")

    print(f"Search completed: {len(channel_ids)} creator candidate(s) found")
    return channel_ids


def fetch_channels_metadata(youtube: Any, channel_ids: List[str]) -> Dict[str, Dict[str, Any]]:
    metadata_by_id: Dict[str, Dict[str, Any]] = {}
    if not channel_ids:
        return metadata_by_id

    for channel_batch in chunks(channel_ids, 50):
        response = execute_youtube_request(
            youtube.channels().list(
                id=",".join(channel_batch),
                part="snippet,statistics,contentDetails",
            ),
            f"metadata for {len(channel_batch)} creator(s)",
        )

        for item in response.get("items", []):
            channel_id = item.get("id")
            if channel_id:
                metadata_by_id[channel_id] = item

    return metadata_by_id


def rank_search_candidates(
    youtube: Any,
    channel_ids: List[str],
    keyword: Optional[str],
    max_results: Optional[int],
    min_subscribers: int = MIN_SUBSCRIBERS_DEFAULT,
    min_total_views: int = MIN_TOTAL_VIEWS_DEFAULT,
) -> List[Dict[str, Any]]:
    """Rank channel search results with cheap metadata filters, without video calls."""
    metadata_by_id = fetch_channels_metadata(youtube, channel_ids)
    ranked: List[Tuple[int, Dict[str, Any]]] = []

    for channel_id in channel_ids:
        item = metadata_by_id.get(channel_id)
        if not item:
            print(f"Filtered out {channel_id}: metadata unavailable")
            continue

        title = item.get("snippet", {}).get("title", channel_id)
        quality = metadata_quality(item, keyword, min_subscribers, min_total_views)
        if not quality["passes"]:
            print(f"Filtered out {title}: {', '.join(quality['reasons'])}")
            continue

        ranked.append((quality["score"], item))

    ranked.sort(key=lambda candidate: candidate[0], reverse=True)
    return [item for _, item in ranked[: clamp_max_results(max_results)]]


def uploads_playlist_id(channel_item: Dict[str, Any]) -> Optional[str]:
    return (
        channel_item.get("contentDetails", {})
        .get("relatedPlaylists", {})
        .get("uploads")
    )


def fetch_recent_video_refs(
    youtube: Any,
    playlist_id: str,
    channel_name: str,
    max_results: int,
) -> List[Dict[str, str]]:
    print("Fetching videos...")
    response = execute_youtube_request(
        youtube.playlistItems().list(
            playlistId=playlist_id,
            part="snippet,contentDetails",
            maxResults=max_results,
        ),
        f"recent videos for {channel_name}",
    )

    videos: List[Dict[str, str]] = []
    for item in response.get("items", []):
        content_details = item.get("contentDetails", {})
        snippet = item.get("snippet", {})
        video_id = content_details.get("videoId") or snippet.get("resourceId", {}).get("videoId")
        if not video_id:
            continue

        videos.append(
            {
                "video_id": video_id,
                "title": snippet.get("title", "Unknown title"),
                "published_at": content_details.get("videoPublishedAt")
                or snippet.get("publishedAt", ""),
            }
        )

    return videos


def fetch_video_details(youtube: Any, video_ids: List[str]) -> Dict[str, Dict[str, Any]]:
    details_by_id: Dict[str, Dict[str, Any]] = {}
    unique_video_ids = list(dict.fromkeys(video_ids))
    if not unique_video_ids:
        return details_by_id

    try:
        for video_batch in chunks(unique_video_ids, 50):
            response = execute_youtube_request(
                youtube.videos().list(
                    id=",".join(video_batch),
                    part="snippet,statistics",
                ),
                f"details for {len(video_batch)} video(s)",
            )
            for item in response.get("items", []):
                video_id = item.get("id")
                if video_id:
                    details_by_id[video_id] = item
    except HttpError as error:
        print(f"Error fetching video details: {describe_http_error(error)}")
    except Exception as error:
        print(f"Error fetching video details: {error}")

    return details_by_id


def build_recent_video(
    video_ref: Dict[str, str],
    video_details: Optional[Dict[str, Any]],
) -> RecentVideo:
    video_id = video_ref["video_id"]
    snippet = (video_details or {}).get("snippet", {})
    statistics = (video_details or {}).get("statistics", {})

    return RecentVideo(
        title=snippet.get("title") or video_ref.get("title", "Unknown title"),
        views=metric_or_restricted(statistics.get("viewCount")),
        upload_date=normalize_date(snippet.get("publishedAt") or video_ref.get("published_at")),
        video_url=video_url(video_id),
    )


def recent_video_dates(recent_videos: List[RecentVideo]) -> List[date]:
    dates: List[date] = []
    for video in recent_videos:
        parsed = parse_normalized_date(video.upload_date)
        if parsed:
            dates.append(parsed)
    return sorted(dates, reverse=True)


def avg_recent_views(recent_videos: List[RecentVideo]) -> Union[int, str]:
    values = [safe_int(video.views) for video in recent_videos]
    numeric_values = [value for value in values if value is not None]
    if not numeric_values:
        return METRIC_RESTRICTED
    return round(sum(numeric_values) / len(numeric_values))


def upload_frequency_label(video_dates: List[date], active_within_days: int) -> Tuple[str, float]:
    if active_within_days <= 0:
        active_within_days = ACTIVE_WITHIN_DAYS_DEFAULT

    cutoff = date.today() - timedelta(days=active_within_days)
    recent_count = sum(1 for value in video_dates if value >= cutoff)
    months = max(active_within_days / 30, 1)
    frequency = round(recent_count / months, 2)
    return f"{frequency:g} uploads/month", frequency


def last_upload_date(video_dates: List[date]) -> str:
    if not video_dates:
        return DATE_NOT_FOUND
    return video_dates[0].strftime("%Y-%m-%d")


def detect_activity_status(video_dates: List[date], active_within_days: int) -> str:
    if not video_dates:
        return "inactive"

    today = date.today()
    days_since_last_upload = (today - video_dates[0]).days
    cutoff = today - timedelta(days=active_within_days)
    recent_upload_count = sum(1 for value in video_dates if value >= cutoff)

    if days_since_last_upload <= 45 and recent_upload_count >= 2:
        return "active"
    if days_since_last_upload <= active_within_days and recent_upload_count >= 1:
        return "semi-active"
    return "inactive"


def score_recency(video_dates: List[date]) -> int:
    if not video_dates:
        return 0
    days_since_last_upload = (date.today() - video_dates[0]).days
    if days_since_last_upload <= 14:
        return 20
    if days_since_last_upload <= 30:
        return 17
    if days_since_last_upload <= 60:
        return 13
    if days_since_last_upload <= 90:
        return 10
    if days_since_last_upload <= 180:
        return 5
    return 0


def score_activity(status: str, frequency: float) -> int:
    if status == "active":
        return min(15, 10 + round(frequency * 2))
    if status == "semi-active":
        return min(10, 5 + round(frequency * 2))
    return 0


def calculate_creator_score(
    subscribers: Optional[int],
    total_views: Optional[int],
    keyword_score: int,
    video_dates: List[date],
    activity_status: str,
    upload_frequency: float,
    company_like: bool,
) -> int:
    score = (
        score_subscribers(subscribers)
        + score_total_views(total_views)
        + score_recency(video_dates)
        + keyword_score
        + score_activity(activity_status, upload_frequency)
    )
    if company_like:
        score -= 20
    return max(0, min(100, round(score)))


def has_recent_upload(video_dates: List[date], active_within_days: int) -> bool:
    cutoff = date.today() - timedelta(days=active_within_days)
    return any(value >= cutoff for value in video_dates)


def build_creator_result(
    channel_id: str,
    channel_item: Dict[str, Any],
    video_refs: List[Dict[str, str]],
    details_by_video_id: Dict[str, Dict[str, Any]],
    keyword: Optional[str] = None,
    active_within_days: int = ACTIVE_WITHIN_DAYS_DEFAULT,
) -> CreatorAudit:
    snippet = channel_item.get("snippet", {})
    statistics = channel_item.get("statistics", {})
    title = snippet.get("title", "Unknown")
    description = snippet.get("description", "")
    recent_videos = [
        build_recent_video(video_ref, details_by_video_id.get(video_ref["video_id"]))
        for video_ref in video_refs
    ]
    dates = recent_video_dates(recent_videos)
    status = detect_activity_status(dates, active_within_days)
    frequency_label, frequency_value = upload_frequency_label(dates, active_within_days)
    keyword_score = keyword_relevance_score(keyword, title, description)
    company_like = looks_like_company_channel(title, description)

    return CreatorAudit(
        channel_name=title,
        channel_id=channel_id,
        subscriber_count=metric_or_restricted(statistics.get("subscriberCount")),
        total_views=metric_or_restricted(statistics.get("viewCount")),
        channel_url=channel_url(channel_id),
        recent_videos=recent_videos,
        creator_score=calculate_creator_score(
            safe_int(statistics.get("subscriberCount")),
            safe_int(statistics.get("viewCount")),
            keyword_score,
            dates,
            status,
            frequency_value,
            company_like,
        ),
        status=status,
        avg_recent_views=avg_recent_views(recent_videos),
        upload_frequency=frequency_label,
        last_upload_date=last_upload_date(dates),
    )


def audit_channel_ids(
    youtube: Any,
    channel_ids: List[str],
    recent_videos: Optional[int] = 10,
    keyword: Optional[str] = None,
    quality_filter: bool = False,
    result_limit: Optional[int] = None,
    min_subscribers: int = MIN_SUBSCRIBERS_DEFAULT,
    min_total_views: int = MIN_TOTAL_VIEWS_DEFAULT,
    active_within_days: int = ACTIVE_WITHIN_DAYS_DEFAULT,
) -> List[CreatorAudit]:
    video_count = clamp_recent_video_count(recent_videos)
    print(f"Starting audit for {len(channel_ids)} creator candidate(s)")

    try:
        metadata_by_id = fetch_channels_metadata(youtube, channel_ids)
    except HttpError as error:
        print(f"Error fetching channel metadata: {describe_http_error(error)}")
        return [] if quality_filter else [fallback_creator(channel_id) for channel_id in channel_ids]
    except Exception as error:
        print(f"Error fetching channel metadata: {error}")
        return [] if quality_filter else [fallback_creator(channel_id) for channel_id in channel_ids]

    refs_by_channel_id: Dict[str, List[Dict[str, str]]] = {}
    candidate_ids: List[str] = []

    for channel_id in channel_ids:
        channel_item = metadata_by_id.get(channel_id)
        if not channel_item:
            print(f"Error processing creator: {channel_id} (metadata unavailable)")
            if not quality_filter:
                candidate_ids.append(channel_id)
            continue

        channel_name = channel_item.get("snippet", {}).get("title", "Unknown")
        quality = metadata_quality(channel_item, keyword, min_subscribers, min_total_views)
        if quality_filter and not quality["passes"]:
            print(f"Filtered out {channel_name}: {', '.join(quality['reasons'])}")
            continue

        candidate_ids.append(channel_id)

    for channel_id in candidate_ids:
        channel_item = metadata_by_id.get(channel_id)
        if not channel_item:
            refs_by_channel_id[channel_id] = []
            continue

        channel_name = channel_item.get("snippet", {}).get("title", "Unknown")
        print(f"Processing: {channel_name}")

        playlist_id = uploads_playlist_id(channel_item)
        if not playlist_id:
            print(f"Error processing creator: {channel_name} (uploads playlist unavailable)")
            refs_by_channel_id[channel_id] = []
            continue

        try:
            refs_by_channel_id[channel_id] = fetch_recent_video_refs(
                youtube,
                playlist_id,
                channel_name,
                video_count,
            )
        except HttpError as error:
            print(f"Error processing creator: {channel_name} ({describe_http_error(error)})")
            refs_by_channel_id[channel_id] = []
        except Exception as error:
            print(f"Error processing creator: {channel_name} ({error})")
            refs_by_channel_id[channel_id] = []

    all_video_ids = [
        video_ref["video_id"]
        for video_refs in refs_by_channel_id.values()
        for video_ref in video_refs
    ]
    details_by_video_id = fetch_video_details(youtube, all_video_ids)

    results: List[CreatorAudit] = []
    for channel_id in candidate_ids:
        channel_item = metadata_by_id.get(channel_id)
        if not channel_item:
            results.append(fallback_creator(channel_id))
            continue

        channel_name = channel_item.get("snippet", {}).get("title", "Unknown")
        try:
            result = build_creator_result(
                channel_id,
                channel_item,
                refs_by_channel_id.get(channel_id, []),
                details_by_video_id,
                keyword=keyword,
                active_within_days=active_within_days,
            )
            if quality_filter:
                dates = recent_video_dates(result.recent_videos)
                if not has_recent_upload(dates, active_within_days):
                    print(f"Filtered out {channel_name}: no upload in last {active_within_days} days")
                    continue
            print(f"Completed: {channel_name} | score={result.creator_score} | status={result.status}")
        except Exception as error:
            print(f"Error processing creator: {channel_name} ({error})")
            result = fallback_creator(channel_id)

        results.append(result)

    if quality_filter:
        results.sort(key=lambda creator: creator.creator_score, reverse=True)
        if result_limit:
            results = results[: clamp_max_results(result_limit)]

    print(f"Audit complete: processed {len(results)} creator(s)")
    return results


def run_keyword_audit(req: AuditSearchRequest) -> List[CreatorAudit]:
    youtube = get_youtube_client()
    requested_results = clamp_max_results(req.max_results)
    search_limit = candidate_search_limit(req.max_results)

    channel_ids = discover_channel_ids(
        youtube,
        keyword=req.keyword,
        region=req.region,
        language=req.language,
        max_results=search_limit,
    )
    if not channel_ids:
        return []

    return audit_channel_ids(
        youtube,
        channel_ids,
        req.recent_videos,
        keyword=req.keyword,
        quality_filter=True,
        result_limit=requested_results,
        min_subscribers=req.min_subscribers or MIN_SUBSCRIBERS_DEFAULT,
        min_total_views=req.min_total_views or MIN_TOTAL_VIEWS_DEFAULT,
        active_within_days=req.active_within_days or ACTIVE_WITHIN_DAYS_DEFAULT,
    )


@router.post("/audit", response_model=List[CreatorAudit])
def audit_keyword(req: AuditSearchRequest) -> List[CreatorAudit]:
    try:
        return run_keyword_audit(req)
    except HttpError as error:
        print(f"Audit search failed: {describe_http_error(error)}")
        raise HTTPException(
            status_code=400,
            detail=f"YouTube API error: {describe_http_error(error)}",
        ) from error
    except HTTPException:
        raise
    except Exception as error:
        print(f"Audit failed: {error}")
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected audit error: {error}",
        ) from error


@router.post("/audit/ids", response_model=AuditResponse)
def audit_channels(req: AuditRequest) -> AuditResponse:
    youtube = get_youtube_client()
    results = audit_channel_ids(youtube, req.channel_ids, req.recent_videos)
    return AuditResponse(total_processed=len(results), results=results)
