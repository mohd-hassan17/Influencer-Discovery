export type SearchRequest = {
  keyword: string;
  region: string;
  language: string;
  max_results: number;
};

export type AuditRequest = SearchRequest & {
  recent_videos: number;
};

export type SearchChannel = {
  channel_id: string;
  channel_title: string;
  description: string;
  thumbnail: string;
};

export type SearchResponse = {
  keyword: string;
  region: string;
  total_found: number;
  channels: SearchChannel[];
};

export type RecentVideo = {
  title: string;
  views: string;
  upload_date: string;
  video_url: string;
  video_id?: string;
  view_count?: string;
  published_at?: string;
};

export type CreatorAudit = {
  channel_name: string;
  channel_id: string;
  subscriber_count: string;
  total_views: string;
  channel_url: string;
  recent_videos: RecentVideo[];
  creator_score: number;
  status: string;
  avg_recent_views: number | string;
  upload_frequency: string;
  last_upload_date: string;
};

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
  (process.env.NODE_ENV === "production" ? "" : "http://localhost:8000");

function assertApiBaseUrl() {
  if (!API_BASE_URL) {
    throw new Error("NEXT_PUBLIC_API_URL is not configured.");
  }
}

async function readError(response: Response) {
  const fallback = `${response.status} ${response.statusText}`.trim();

  try {
    const data = (await response.json()) as { detail?: unknown; message?: unknown };
    const detail = data.detail ?? data.message;

    if (Array.isArray(detail)) {
      return detail
        .map((item) =>
          typeof item === "object" && item !== null && "msg" in item
            ? String(item.msg)
            : String(item),
        )
        .join(", ");
    }

    if (detail) {
      return String(detail);
    }
  } catch {
    try {
      const text = await response.text();
      if (text) {
        return text;
      }
    } catch {
      return fallback;
    }
  }

  return fallback;
}

async function postJson<TResponse, TPayload>(path: string, payload: TPayload) {
  assertApiBaseUrl();

  const response = await fetch(`${API_BASE_URL}${path}`, {
    body: JSON.stringify(payload),
    headers: {
      "Content-Type": "application/json",
    },
    method: "POST",
  });

  if (!response.ok) {
    throw new Error(await readError(response));
  }

  return (await response.json()) as TResponse;
}

function filenameFromDisposition(disposition: string | null, fallback: string) {
  if (!disposition) {
    return fallback;
  }

  const match = disposition.match(/filename\*?=(?:UTF-8''|")?([^";]+)/i);
  const raw = match?.[1]?.replace(/"$/, "");

  if (!raw) {
    return fallback;
  }

  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

async function downloadExport(path: string, results: CreatorAudit[], fallbackName: string) {
  assertApiBaseUrl();

  const response = await fetch(`${API_BASE_URL}${path}`, {
    body: JSON.stringify({
      filename: "influencer_audit",
      results,
    }),
    headers: {
      "Content-Type": "application/json",
    },
    method: "POST",
  });

  if (!response.ok) {
    throw new Error(await readError(response));
  }

  const blob = await response.blob();
  const filename = filenameFromDisposition(
    response.headers.get("content-disposition"),
    fallbackName,
  );
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");

  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);

  return filename;
}

export function searchChannels(payload: SearchRequest) {
  return postJson<SearchResponse, SearchRequest>("/search", payload);
}

export function auditCreators(payload: AuditRequest) {
  return postJson<CreatorAudit[], AuditRequest>("/audit", payload);
}

export function exportCsv(results: CreatorAudit[]) {
  return downloadExport("/export/csv", results, "influencer_audit.csv");
}

export function exportJson(results: CreatorAudit[]) {
  return downloadExport("/export/json", results, "influencer_audit.json");
}
