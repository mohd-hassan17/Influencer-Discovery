"use client";

import { AnimatePresence, motion } from "motion/react";
import { SearchX, Sparkles } from "lucide-react";

import { ChannelCard } from "@/components/ChannelCard";
import { Skeleton } from "@/components/ui/skeleton";
import type { CreatorAudit } from "@/lib/api";

type ResultsTableProps = {
  creators: CreatorAudit[];
  hasSearched: boolean;
  isLoading: boolean;
  region: string;
  skeletonCount: number;
  thumbnailsById: Record<string, string>;
};

export function ResultsTable({
  creators,
  hasSearched,
  isLoading,
  region,
  skeletonCount,
  thumbnailsById,
}: ResultsTableProps) {
  const remainingSkeletons = isLoading ? Math.max(0, skeletonCount - creators.length) : 0;

  if (!hasSearched && creators.length === 0 && !isLoading) {
    return (
      <EmptyState
        icon={<Sparkles className="size-5" />}
        title="Ready for discovery"
        text="Choose a market and keyword to begin."
      />
    );
  }

  if (hasSearched && creators.length === 0 && !isLoading) {
    return (
      <EmptyState
        icon={<SearchX className="size-5" />}
        title="No qualified creators found"
        text="Try a broader keyword or a different region."
      />
    );
  }

  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      <AnimatePresence initial={false}>
        {creators.map((creator, index) => (
          <motion.div
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            initial={{ opacity: 0, y: 12 }}
            key={creator.channel_id}
            transition={{ delay: Math.min(index * 0.03, 0.18), duration: 0.24, ease: "easeOut" }}
          >
            <ChannelCard
              creator={creator}
              region={region}
              thumbnail={thumbnailsById[creator.channel_id]}
            />
          </motion.div>
        ))}
      </AnimatePresence>

      {Array.from({ length: remainingSkeletons }).map((_, index) => (
        <ChannelSkeleton key={`skeleton-${index}`} />
      ))}
    </div>
  );
}

function ChannelSkeleton() {
  return (
    <div className="rounded-lg border border-border/80 bg-card p-4 shadow-[0_18px_55px_-46px_oklch(0_0_0)]">
      <div className="flex gap-4">
        <Skeleton className="size-14 rounded-md" />
        <div className="min-w-0 flex-1 space-y-2">
          <Skeleton className="h-5 w-3/4" />
          <div className="flex gap-2">
            <Skeleton className="h-5 w-20 rounded-full" />
            <Skeleton className="h-5 w-16 rounded-full" />
          </div>
        </div>
      </div>
      <div className="mt-5 grid grid-cols-3 gap-2">
        <Skeleton className="h-16 rounded-lg" />
        <Skeleton className="h-16 rounded-lg" />
        <Skeleton className="h-16 rounded-lg" />
      </div>
      <div className="mt-4 space-y-2 rounded-lg border border-border/70 bg-secondary/35 p-3">
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-11/12" />
        <Skeleton className="h-4 w-10/12" />
      </div>
      <div className="mt-4 flex gap-2">
        <Skeleton className="h-7 w-28 rounded-full" />
        <Skeleton className="h-7 w-24 rounded-full" />
      </div>
    </div>
  );
}

type EmptyStateProps = {
  icon: React.ReactNode;
  text: string;
  title: string;
};

function EmptyState({ icon, text, title }: EmptyStateProps) {
  return (
    <div className="flex min-h-72 items-center justify-center rounded-lg border border-dashed border-border bg-card/60 p-8 text-center">
      <div className="max-w-sm">
        <div className="mx-auto flex size-11 items-center justify-center rounded-lg border border-border bg-background text-muted-foreground">
          {icon}
        </div>
        <h3 className="mt-4 text-base font-semibold text-foreground">{title}</h3>
        <p className="mt-1 text-sm text-muted-foreground">{text}</p>
      </div>
    </div>
  );
}
