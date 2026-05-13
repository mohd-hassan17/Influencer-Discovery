# Influencer Discovery Engine 🚀
**Built for Barcode Entertainment × YKONE**

A Python + FastAPI tool that discovers and audits YouTube influencers by niche and region.

---

## Setup

### 1. Get YouTube API Key
1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Create a new project
3. Go to **APIs & Services → Enable APIs**
4. Search and enable **"YouTube Data API v3"**
5. Go to **Credentials → Create Credentials → API Key**
6. Copy the key

### 2. Configure Environment
```bash
# Copy the example file
cp .env.example .env

# Open .env and paste your API key
YOUTUBE_API_KEY=your_actual_key_here
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the Server
```bash
uvicorn main:app --reload
```

### 5. Open API Docs
Visit: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## API Endpoints

### `POST /search` — Find Channels
```json
{
  "keyword": "Tech India",
  "region": "IN",
  "language": "en",
  "max_results": 10
}
```

### `POST /search/ids` — Get Channel IDs only
Same body as above — returns just the IDs for batch processing.

### `GET /health` — Check API key status

---

## Region Codes
| Country | Code |
|---------|------|
| India | IN |
| USA | US |
| UK | GB |
| UAE | AE |

## Language Codes
| Language | Code |
|----------|------|
| English | en |
| Hindi | hi |
| Arabic | ar |

---

## Project Structure
```
influencer-engine/
├── main.py          # Module 1 — Search & Discovery
├── metadata.py      # Module 2 — Data Extraction (coming)
├── export.py        # Module 4 — CSV Export (coming)
├── requirements.txt
├── .env             # Your API key (never commit this)
├── .env.example     # Template
└── README.md
```