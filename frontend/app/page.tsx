"use client";

import { useMemo, useRef, useState } from "react";
import { AlertCircle, CheckCircle2, Database, Search, ShieldCheck } from "lucide-react";

import { ExportBar } from "@/components/ExportBar";
import { ProgressBar } from "@/components/ProgressBar";
import { ResultsTable } from "@/components/ResultsTable";
import { SearchFilters, SearchForm } from "@/components/SearchForm";
import {
  auditCreators,
  CreatorAudit,
  exportCsv,
  exportJson,
  searchChannels,
  SearchResponse,
} from "@/lib/api";
import { cn } from "@/lib/utils";

type Phase = "idle" | "searching" | "auditing" | "revealing" | "complete" | "error";
type ExportKind = "csv" | "json";

const INITIAL_FILTERS: SearchFilters = {
  keyword: "",
  language: "en",
  maxResults: 8,
  recentVideos: 8,
  region: "IN",
};

function sleep(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

export default function Home() {
  const [filters, setFilters] = useState<SearchFilters>(INITIAL_FILTERS);
  const [submittedFilters, setSubmittedFilters] = useState<SearchFilters>(INITIAL_FILTERS);
  const [phase, setPhase] = useState<Phase>("idle");
  const [progress, setProgress] = useState(0);
  const [progressText, setProgressText] = useState("Ready");
  const [error, setError] = useState<string | null>(null);
  const [searchResponse, setSearchResponse] = useState<SearchResponse | null>(null);
  const [allResults, setAllResults] = useState<CreatorAudit[]>([]);
  const [revealedResults, setRevealedResults] = useState<CreatorAudit[]>([]);
  const [exporting, setExporting] = useState<ExportKind | null>(null);
  const runId = useRef(0);

  const isLoading = phase === "searching" || phase === "auditing" || phase === "revealing";
  const hasSearched = phase !== "idle" || Boolean(searchResponse) || revealedResults.length > 0;
  const skeletonCount =
    phase === "searching"
      ? submittedFilters.maxResults
      : Math.max(searchResponse?.channels.length ?? 0, submittedFilters.maxResults);

  const thumbnailsById = useMemo(() => {
    return Object.fromEntries(
      (searchResponse?.channels ?? []).map((channel) => [channel.channel_id, channel.thumbnail]),
    );
  }, [searchResponse]);

  async function handleSubmit(nextFilters: SearchFilters) {
    const keyword = nextFilters.keyword.trim();

    if (!keyword) {
      return;
    }

    const currentRun = runId.current + 1;
    runId.current = currentRun;
    const payload = {
      keyword,
      language: nextFilters.language,
      max_results: nextFilters.maxResults,
      region: nextFilters.region,
    };
    const normalizedFilters = {
      ...nextFilters,
      keyword,
    };

    setSubmittedFilters(normalizedFilters);
    setPhase("searching");
    setProgress(8);
    setProgressText("Searching ranked channels");
    setError(null);
    setSearchResponse(null);
    setAllResults([]);
    setRevealedResults([]);

    try {
      const searchResult = await searchChannels(payload);

      if (runId.current !== currentRun) {
        return;
      }

      setSearchResponse(searchResult);
      setPhase("auditing");
      setProgress(30);
      setProgressText(
        searchResult.total_found > 0
          ? `Auditing ${searchResult.total_found} creator candidates`
          : "No ranked channels returned",
      );

      const audited = await auditCreators({
        ...payload,
        recent_videos: nextFilters.recentVideos,
      });

      if (runId.current !== currentRun) {
        return;
      }

      setAllResults(audited);
      setPhase("revealing");

      if (audited.length === 0) {
        setProgress(100);
        setProgressText("No qualified active creators");
        setPhase("complete");
        return;
      }

      for (let index = 0; index < audited.length; index += 1) {
        if (runId.current !== currentRun) {
          return;
        }

        const nextVisible = audited.slice(0, index + 1);
        const nextProgress = 56 + ((index + 1) / audited.length) * 42;

        setRevealedResults(nextVisible);
        setProgress(Math.min(98, nextProgress));
        setProgressText(`Added ${audited[index].channel_name}`);
        await sleep(120);
      }

      if (runId.current !== currentRun) {
        return;
      }

      setProgress(100);
      setProgressText(`${audited.length} creators ready`);
      setPhase("complete");
    } catch (cause) {
      if (runId.current !== currentRun) {
        return;
      }

      setPhase("error");
      setProgress(0);
      setProgressText("Request failed");
      setError(cause instanceof Error ? cause.message : "Something went wrong.");
    }
  }

  async function handleExport(kind: ExportKind) {
    if (allResults.length === 0 || exporting) {
      return;
    }

    setExporting(kind);
    setError(null);

    try {
      if (kind === "csv") {
        await exportCsv(allResults);
      } else {
        await exportJson(allResults);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Export failed.");
    } finally {
      setExporting(null);
    }
  }

  return (
    <main className="min-h-screen px-4 py-6 sm:px-6 lg:px-8">
      <div className="mx-auto flex w-full max-w-7xl flex-col gap-6">
        <header className="flex flex-col gap-5 rounded-lg border border-border/70 bg-card/70 p-4 shadow-[0_20px_70px_-52px_oklch(0_0_0)] sm:p-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-start gap-4">
            <div className="flex size-11 shrink-0 items-center justify-center rounded-lg border border-border bg-foreground text-background shadow-sm">
              <Search className="size-5" />
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-muted-foreground">
                YouTube Creator Audit
              </p>
              <h1 className="mt-2 text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
                Influencer Discovery Engine
              </h1>
              <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">
                Find active creators by market, language, audience scale, and recent upload behavior.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-2 sm:min-w-105">
            <HeaderStat icon={<Database className="size-4" />} label="Search" value="Ranked" />
            <HeaderStat icon={<ShieldCheck className="size-4" />} label="Audit" value="Quality" />
            <HeaderStat icon={<CheckCircle2 className="size-4" />} label="Export" value="Ready" />
          </div>
        </header>

        <SearchForm
          isLoading={isLoading}
          onChange={setFilters}
          onSubmit={handleSubmit}
          value={filters}
        />

        {error ? (
          <div className="flex items-start gap-3 rounded-lg border border-destructive/20 bg-destructive/10 p-4 text-sm text-destructive">
            <AlertCircle className="mt-0.5 size-4 shrink-0" />
            <div>
              <p className="font-medium">Request failed</p>
              <p className="mt-1 text-destructive/85">{error}</p>
            </div>
          </div>
        ) : null}

        <ProgressBar
          current={progressText}
          isVisible={isLoading || phase === "complete"}
          label={getProgressLabel(phase)}
          value={progress}
        />

        <section className="space-y-4">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-muted-foreground">
                Results
              </p>
              <h2 className="mt-1 text-xl font-semibold tracking-tight text-foreground">
                Creator shortlist
              </h2>
            </div>
            <p className="text-sm tabular-nums text-muted-foreground">
              {revealedResults.length} / {allResults.length || searchResponse?.total_found || 0} ready
            </p>
          </div>

          <ResultsTable
            creators={revealedResults}
            hasSearched={hasSearched}
            isLoading={isLoading}
            region={submittedFilters.region}
            skeletonCount={skeletonCount}
            thumbnailsById={thumbnailsById}
          />
        </section>

        {phase === "complete" && allResults.length > 0 ? (
          <ExportBar exporting={exporting} onExport={handleExport} results={allResults} />
        ) : null}
      </div>
    </main>
  );
}

type HeaderStatProps = {
  icon: React.ReactNode;
  label: string;
  value: string;
};

function HeaderStat({ icon, label, value }: HeaderStatProps) {
  return (
    <div className={cn("rounded-lg border border-border/70 bg-background p-3")}>
      <div className="flex items-center gap-2 text-muted-foreground">
        {icon}
        <span className="text-xs">{label}</span>
      </div>
      <p className="mt-2 text-sm font-semibold text-foreground">{value}</p>
    </div>
  );
}

function getProgressLabel(phase: Phase) {
  if (phase === "searching") {
    return "Searching";
  }

  if (phase === "auditing") {
    return "Auditing";
  }

  if (phase === "revealing") {
    return "Publishing results";
  }

  if (phase === "complete") {
    return "Complete";
  }

  return "Working";
}
