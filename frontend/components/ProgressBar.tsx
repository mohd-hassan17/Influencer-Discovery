"use client";

import { AnimatePresence, motion } from "motion/react";

import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";

type ProgressBarProps = {
  current?: string;
  isVisible: boolean;
  label: string;
  value: number;
};

export function ProgressBar({ current, isVisible, label, value }: ProgressBarProps) {
  return (
    <AnimatePresence>
      {isVisible ? (
        <motion.div
          animate={{ opacity: 1, y: 0 }}
          aria-live="polite"
          className="rounded-lg border border-border/80 bg-card p-4 shadow-[0_18px_55px_-46px_oklch(0_0_0)]"
          exit={{ opacity: 0, y: -6 }}
          initial={{ opacity: 0, y: -6 }}
          role="status"
          transition={{ duration: 0.2 }}
        >
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-sm font-medium text-foreground">{label}</p>
              {current ? <p className="mt-0.5 text-xs text-muted-foreground">{current}</p> : null}
            </div>
            <span className="rounded-full border border-border bg-background px-2.5 py-1 text-xs font-semibold tabular-nums text-foreground">
              {Math.round(value)}%
            </span>
          </div>
          <Progress
            className={cn("h-2 bg-secondary", value >= 100 && "[&_[data-slot=progress-indicator]]:bg-emerald-500")}
            value={value}
          />
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}
