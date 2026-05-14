"use client";

import { ExternalLink, Eye, Gauge, Radio, Users } from "lucide-react";
import Image from "next/image";

import type { CreatorAudit } from "@/lib/api";
import {
  formatCompactNumber,
  formatDate,
  initialsFromName,
  parseMetric,
  regionLabel,
} from "@/lib/format";
import { cn } from "@/lib/utils";

type ChannelCardProps = {
  creator: CreatorAudit;
  region: string;
  thumbnail?: string;
};

export function ChannelCard({ creator, region, thumbnail }: ChannelCardProps) {
  const recentVideos = creator.recent_videos.slice(0, 3);
  const status = creator.status || "unknown";
  const statusTone = getStatusTone(status);

  return (
    <article className="group h-full rounded-lg border border-border/80 bg-card p-4 shadow-[0_18px_55px_-46px_oklch(0_0_0)] transition duration-200 hover:-translate-y-0.5 hover:border-foreground/15 hover:shadow-[0_22px_70px_-48px_oklch(0_0_0)]">
      <div className="flex gap-4">
        <div className="relative size-14 shrink-0 overflow-hidden rounded-md border border-border bg-muted">
          {thumbnail ? (
            <Image
              alt=""
              className="size-full object-cover"
              height={56}
              loading="lazy"
              src={thumbnail}
              unoptimized
              width={56}
            />
          ) : (
            <div className="flex size-full items-center justify-center bg-secondary text-sm font-semibold text-secondary-foreground">
              {initialsFromName(creator.channel_name)}
            </div>
          )}
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <h3 className="truncate text-base font-semibold leading-6 text-foreground">
                {creator.channel_name}
              </h3>
              <div className="mt-1 flex flex-wrap items-center gap-1.5">
                <span className="rounded-full border border-border bg-secondary/70 px-2 py-0.5 text-xs font-medium text-secondary-foreground">
                  {regionLabel(region)}
                </span>
                <span
                  className={cn(
                    "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium",
                    statusTone,
                  )}
                >
                  <Radio className="size-3" />
                  {status}
                </span>
              </div>
            </div>

            <a
              aria-label={`Open ${creator.channel_name} on YouTube`}
              className="inline-flex size-8 shrink-0 items-center justify-center rounded-lg border border-border bg-background text-muted-foreground transition hover:border-foreground/20 hover:text-foreground focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/40"
              href={creator.channel_url}
              rel="noreferrer"
              target="_blank"
            >
              <ExternalLink className="size-4" />
            </a>
          </div>
        </div>
      </div>

      <dl className="mt-5 grid grid-cols-3 gap-2">
        <Metric label="Subscribers" value={formatCompactNumber(creator.subscriber_count)}>
          <Users className="size-3.5" />
        </Metric>
        <Metric label="Views" value={formatCompactNumber(creator.total_views)}>
          <Eye className="size-3.5" />
        </Metric>
        <Metric label="Score" value={`${creator.creator_score}`}>
          <Gauge className="size-3.5" />
        </Metric>
      </dl>

      <div className="mt-4 grid gap-2 rounded-lg border border-border/70 bg-secondary/35 p-3 text-sm">
        <div className="flex items-center justify-between gap-3">
          <span className="text-muted-foreground">Last upload</span>
          <span className="font-medium text-foreground">{formatDate(creator.last_upload_date)}</span>
        </div>
        <div className="flex items-center justify-between gap-3">
          <span className="text-muted-foreground">Recent average</span>
          <span className="font-medium text-foreground">
            {formatCompactNumber(creator.avg_recent_views)}
          </span>
        </div>
        <div className="flex items-center justify-between gap-3">
          <span className="text-muted-foreground">Frequency</span>
          <span className="font-medium text-foreground">{creator.upload_frequency}</span>
        </div>
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        {recentVideos.length > 0 ? (
          recentVideos.map((video) => (
            <a
              className="max-w-full rounded-full border border-border bg-background px-2.5 py-1 text-xs text-muted-foreground transition hover:border-foreground/20 hover:text-foreground focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/40"
              href={video.video_url}
              key={`${creator.channel_id}-${video.video_url}-${video.title}`}
              rel="noreferrer"
              target="_blank"
              title={video.title}
            >
              <span className="line-clamp-1">
                {formatCompactNumber(parseMetric(video.views))} views · {formatDate(video.upload_date)}
              </span>
            </a>
          ))
        ) : (
          <span className="rounded-full border border-border bg-background px-2.5 py-1 text-xs text-muted-foreground">
            No recent uploads
          </span>
        )}
      </div>
    </article>
  );
}

type MetricProps = {
  children: React.ReactNode;
  label: string;
  value: string;
};

function Metric({ children, label, value }: MetricProps) {
  return (
    <div className="rounded-lg border border-border/70 bg-background p-3">
      <dt className="flex items-center gap-1.5 text-xs text-muted-foreground">
        {children}
        {label}
      </dt>
      <dd className="mt-1 truncate text-sm font-semibold tabular-nums text-foreground">{value}</dd>
    </div>
  );
}

function getStatusTone(status: string) {
  const normalized = status.toLowerCase();

  if (normalized.includes("inactive")) {
    return "border-amber-500/20 bg-amber-500/10 text-amber-700 dark:text-amber-300";
  }

  if (normalized.includes("active")) {
    return "border-emerald-500/20 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300";
  }

  return "border-border bg-background text-muted-foreground";
}
