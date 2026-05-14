# Influencer Discovery Engine

Built for the Barcode Entertainment x YKONE influencer discovery assignment.

This FastAPI backend discovers YouTube creators by keyword, region, and language, then audits creator and recent-video metadata using the YouTube Data API v3. It does not download videos.

## Features

- YouTube creator discovery by keyword/category
- Region and language filtering
- Channel ID extraction
- Assignment-ready metadata audit endpoint
- Recent video metadata with normalized upload dates
- CSV and JSON export with timestamped filenames
- 2-second delay between YouTube API requests
- Graceful fallback values for unavailable metrics

## Live Demo

Frontend

https://influencer-discovery-lemon.vercel.app/

Backend API

https://influencer-engine-api.onrender.com

Loom Demo

https://www.loom.com/share/0d43d0794cbd4d1f861083c1cce2f8ef

![alt text](images/image-3.png)

![alt text](images/image.png)

![alt text](images/image-1.png)

CSV / JSON Export

![alt text](images/image-2.png)

## Setup

### 1. Create a YouTube API key

1. Open `https://console.cloud.google.com`
2. Create or select a Google Cloud project
3. Enable `YouTube Data API v3`
4. Go to `APIs & Services > Credentials`
5. Create an API key

### 2. Configure environment

```bash
cp .env.example .env
```

Add your key:

```bash
YOUTUBE_API_KEY=your_actual_key_here
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run locally

```bash
uvicorn main:app --reload
```

Open the API docs at `http://localhost:8000/docs`.

## API Endpoints

### `POST /search`

Find YouTube channels by keyword, region, and language.

```json
{
  "keyword": "Tech India",
  "region": "IN",
  "language": "en",
  "max_results": 10
}
```

### `POST /search/ids`

Returns only discovered channel IDs for batch workflows.

```json
{
  "keyword": "Tech India",
  "region": "IN",
  "channel_ids": ["UC..."],
  "count": 1
}
```

### `POST /audit`

Assignment-ready endpoint. It searches creators from the keyword request, fetches channel metadata, fetches recent video metadata, and returns a plain list of audited creators.

Request:

```json
{
  "keyword": "Tech India",
  "region": "IN",
  "language": "en",
  "max_results": 5
}
```

Response:

```json
[
  {
    "channel_name": "TechBurner",
    "channel_id": "UCexample",
    "subscriber_count": "1234567",
    "total_views": "987654321",
    "channel_url": "https://www.youtube.com/channel/UCexample",
    "recent_videos": [
      {
        "title": "Latest Phone Review",
        "views": "456789",
        "upload_date": "2026-05-01",
        "video_url": "https://www.youtube.com/watch?v=abc123"
      }
    ],
    "creator_score": 87,
    "status": "active",
    "avg_recent_views": 120000,
    "upload_frequency": "2.7 uploads/month",
    "last_upload_date": "2026-05-13"
  }
]
```

Quality defaults:

- Minimum subscribers: `10000`
- Minimum total views: `100000`
- At least 1 upload in the last `90` days
- Results are sorted by `creator_score`

Fallback values:

- Missing dates return `"Date not found"`
- Hidden or unavailable metrics return `"Metric restricted"`
- If one creator fails, the server logs the error and continues processing the remaining creators

### `POST /audit/ids`

Batch audit endpoint for known channel IDs.

```json
{
  "channel_ids": ["UCexample1", "UCexample2"],
  "recent_videos": 10
}
```

### `POST /pipeline/csv`

Runs the full workflow in one call: search, audit, and CSV export.

```json
{
  "keyword": "Tech India",
  "region": "IN",
  "language": "en",
  "max_results": 5,
  "recent_videos": 10,
  "filename": "barcode_audit"
}
```

### `POST /export/csv`

Exports audit results to a timestamped CSV file in `outputs/` and returns the file as a download.

```json
{
  "filename": "influencer_audit",
  "results": [
    {
      "channel_name": "TechBurner",
      "channel_id": "UCexample",
      "subscriber_count": "1234567",
      "total_views": "987654321",
      "channel_url": "https://www.youtube.com/channel/UCexample",
      "recent_videos": []
    }
  ]
}
```

### `POST /export/json`

Exports audit results to a timestamped JSON file in `outputs/` and returns the file as a download.

### `GET /exports`

Lists saved export files.

### `GET /health`

Checks server status and whether `YOUTUBE_API_KEY` is loaded.

## Optimization Strategy

- The backend uses metadata-only YouTube API endpoints.
- It never downloads video files.
- `/audit` oversamples search candidates, fetches channel metadata in a batched `channels.list` request, filters low-quality/company-style channels, reads upload playlists for recent video IDs, and batches `videos.list` calls for video stats.
- `/search` uses cheap metadata ranking so it avoids obvious low-quality or irrelevant channels without fetching recent videos.
- Recent video count is clamped to 5-10 to keep output assignment-ready and avoid unnecessary quota usage.
- Duplicate video IDs are de-duplicated before video metadata lookup.
- Creator ranking combines subscribers, total views, upload recency, keyword relevance, and recent activity.

## Rate Limiting And Resilience

- All YouTube API calls go through a shared request wrapper.
- The wrapper enforces a process-wide 2-second delay between requests.
- Creator-level failures are caught and logged.
- The audit continues even if one creator has missing metadata, restricted metrics, deleted videos, or unavailable upload playlists.

## Frontend Experience

The frontend is built with Next.js and Tailwind CSS and provides a responsive dashboard experience for influencer discovery and auditing.

### Features

* Keyword-based influencer discovery
* Region and language filtering
* Progressive audit loading states
* Responsive creator analytics cards
* Real-time audit progress tracking
* CSV and JSON export actions
* Mobile-first responsive layout
* Modern SaaS-inspired UI

### Frontend Workflow

```text
Search → Discover Creators → Audit Metadata → Display Insights → Export Results
```

The frontend first calls `/search` for instant creator discovery, then progressively enriches creator cards using `/audit` for a smoother UX experience.

Example terminal logs:

```text
Processing: TechBurner
Fetching videos...
Completed: TechBurner
Error processing creator: XYZ
```

## Deployment

### Render

Use these settings:

- Runtime: Python 3
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Environment variable: `YOUTUBE_API_KEY`

### Railway

Use these settings:

- Build: automatic Python build or `pip install -r requirements.txt`
- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Environment variable: `YOUTUBE_API_KEY`

## Project Structure

```text
influencer-engine/
│
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app and search routes
│   │   ├── metadata.py        # Audit engine and metadata extraction
│   │   └── export.py          # CSV/JSON export utilities
│   │
│   ├── requirements.txt
│   ├── .env.example
│   ├── outputs/               # Generated CSV/JSON exports
│   └── README.md
│
├── frontend/
│   ├── app/
│   │   ├── page.tsx           # Main dashboard page
│   │   ├── layout.tsx         # Root layout
│   │   └── globals.css        # Global styles and theme
│   │
│   ├── components/
│   │   ├── SearchForm.tsx     # Filters and search UI
│   │   ├── ChannelCard.tsx    # Creator result cards
│   │   ├── ResultsTable.tsx   # Responsive results grid
│   │   ├── ProgressBar.tsx    # Audit progress tracking
│   │   └── ExportBar.tsx      # CSV/JSON export actions
│   │
│   ├── lib/
│   │   └── api.ts             # Backend API integration
│   │
│   ├── public/
│   ├── package.json
│   └── .env.local
│
└── sample_outputs/
    ├── influencer_audit.csv
    └── influencer_audit.json
```


## Compatibility

- Python 3.10+
- FastAPI
- Render
- Railway
