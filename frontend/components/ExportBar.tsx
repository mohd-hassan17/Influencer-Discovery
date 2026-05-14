"use client";

import { Download, FileJson, FileSpreadsheet } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import type { CreatorAudit } from "@/lib/api";
import { formatCompactNumber, formatInteger, parseMetric } from "@/lib/format";

type ExportKind = "csv" | "json";

type ExportBarProps = {
  exporting: ExportKind | null;
  onExport: (kind: ExportKind) => void;
  results: CreatorAudit[];
};

export function ExportBar({ exporting, onExport, results }: ExportBarProps) {
  const stats = getStats(results);

  return (
    <div className="sticky bottom-4 z-20 rounded-lg border border-border/80 bg-card/95 p-3 shadow-[0_24px_90px_-44px_oklch(0_0_0)] backdrop-blur supports-backdrop-filter:bg-card/85">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <SummaryMetric label="Creators" value={formatInteger(stats.total)} />
          <SummaryMetric label="Active" value={formatInteger(stats.active)} />
          <SummaryMetric label="Subscribers" value={formatCompactNumber(stats.subscribers)} />
          <SummaryMetric label="Avg score" value={formatInteger(stats.avgScore)} />
        </div>

        <div className="flex flex-col gap-2 sm:flex-row">
          <p className="pt-2">Recent videos included in export </p>
          <Button
            className="h-10 rounded-lg"
            disabled={Boolean(exporting)}
            onClick={() => onExport("csv")}
            type="button"
            variant="outline"
          >
            {exporting === "csv" ? <Spinner className="size-4" /> : <FileSpreadsheet className="size-4" />}
            Export CSV
            <Download className="size-4" />
          </Button>
          <Button
            className="h-10 rounded-lg"
            disabled={Boolean(exporting)}
            onClick={() => onExport("json")}
            type="button"
          >
            {exporting === "json" ? <Spinner className="size-4" /> : <FileJson className="size-4" />}
            Export JSON
            <Download className="size-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}

type SummaryMetricProps = {
  label: string;
  value: string;
};

function SummaryMetric({ label, value }: SummaryMetricProps) {
  return (
    <div className="rounded-lg border border-border/70 bg-background px-3 py-2">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-0.5 text-sm font-semibold tabular-nums text-foreground">{value}</p>
    </div>
  );
}

function getStats(results: CreatorAudit[]) {
  const active = results.filter((creator) => {
    const status = creator.status.toLowerCase();
    return status.includes("active") && !status.includes("inactive");
  }).length;
  const subscribers = results.reduce(
    (sum, creator) => sum + (parseMetric(creator.subscriber_count) ?? 0),
    0,
  );
  const avgScore =
    results.length > 0
      ? Math.round(results.reduce((sum, creator) => sum + creator.creator_score, 0) / results.length)
      : 0;

  return {
    active,
    avgScore,
    subscribers,
    total: results.length,
  };
}
