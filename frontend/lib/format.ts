const METRIC_RESTRICTED = "Metric restricted";
const DATE_NOT_FOUND = "Date not found";

export const REGION_NAMES: Record<string, string> = {
  AE: "United Arab Emirates",
  AU: "Australia",
  BR: "Brazil",
  CA: "Canada",
  DE: "Germany",
  FR: "France",
  GB: "United Kingdom",
  IN: "India",
  JP: "Japan",
  KR: "South Korea",
  SG: "Singapore",
  US: "United States",
};

export function parseMetric(value: number | string | null | undefined) {
  if (typeof value === "number" && Number.isFinite(value)) {
    return value;
  }

  if (!value || value === METRIC_RESTRICTED) {
    return null;
  }

  const parsed = Number(String(value).replace(/,/g, "").trim());
  return Number.isFinite(parsed) ? parsed : null;
}

export function formatCompactNumber(value: number | string | null | undefined) {
  const parsed = parseMetric(value);

  if (parsed === null) {
    return "Restricted";
  }

  return new Intl.NumberFormat("en", {
    maximumFractionDigits: parsed >= 1000 ? 1 : 0,
    notation: "compact",
  }).format(parsed);
}

export function formatInteger(value: number | string | null | undefined) {
  const parsed = parseMetric(value);

  if (parsed === null) {
    return "Restricted";
  }

  return new Intl.NumberFormat("en").format(parsed);
}

export function formatDate(value: string | null | undefined) {
  if (!value || value === DATE_NOT_FOUND) {
    return "No upload date";
  }

  const date = new Date(`${value}T00:00:00`);

  if (Number.isNaN(date.getTime())) {
    return "No upload date";
  }

  return new Intl.DateTimeFormat("en", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(date);
}

export function initialsFromName(value: string) {
  const parts = value
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2);

  return parts.map((part) => part[0]?.toUpperCase()).join("") || "ID";
}

export function regionLabel(code: string) {
  return REGION_NAMES[code] ?? code;
}
