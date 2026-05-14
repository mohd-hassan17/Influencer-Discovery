"use client";

import { FormEvent } from "react";
import { ArrowRight, Globe2, Languages, Search, SlidersHorizontal } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { Spinner } from "@/components/ui/spinner";
import { regionLabel } from "@/lib/format";
import { cn } from "@/lib/utils";

export type SearchFilters = {
  keyword: string;
  region: string;
  language: string;
  maxResults: number;
  recentVideos: number;
};

type SearchFormProps = {
  isLoading: boolean;
  onChange: (value: SearchFilters) => void;
  onSubmit: (value: SearchFilters) => void;
  value: SearchFilters;
};

const REGION_OPTIONS = ["IN", "US", "GB", "CA", "AU", "AE", "SG", "DE", "FR", "BR", "JP", "KR"];

const LANGUAGE_OPTIONS = [
  { label: "English", value: "en" },
  { label: "Hindi", value: "hi" },
  { label: "Spanish", value: "es" },
  { label: "Portuguese", value: "pt" },
  { label: "French", value: "fr" },
  { label: "German", value: "de" },
  { label: "Japanese", value: "ja" },
  { label: "Korean", value: "ko" },
];

export function SearchForm({ isLoading, onChange, onSubmit, value }: SearchFormProps) {
  function update(patch: Partial<SearchFilters>) {
    onChange({ ...value, ...patch });
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSubmit({
      ...value,
      keyword: value.keyword.trim(),
    });
  }

  return (
    <form
      className="rounded-lg border border-border/80 bg-card/95 p-4 shadow-[0_20px_70px_-48px_oklch(0_0_0)] sm:p-5 lg:p-6"
      onSubmit={handleSubmit}
    >
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.25fr)_minmax(280px,0.75fr)]">
        <div className="space-y-2">
          <Label className="text-xs font-semibold uppercase tracking-[0.12em] text-muted-foreground">
            Keyword
          </Label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-4 top-1/2 size-5 -translate-y-1/2 text-muted-foreground" />
            <Input
              aria-label="Keyword"
              autoComplete="off"
              className="h-14 rounded-lg border-border bg-background pl-12 pr-4 text-[1rem] shadow-inner shadow-black/[0.015] placeholder:text-muted-foreground/70 focus-visible:ring-4"
              disabled={isLoading}
              onChange={(event) => update({ keyword: event.target.value })}
              placeholder="Tech reviewers, SaaS creators, beauty channels..."
              required
              value={value.keyword}
            />
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-2">
            <Label className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              <Globe2 className="size-3.5" />
              Region
            </Label>
            <Select
              disabled={isLoading}
              onValueChange={(region) => update({ region })}
              value={value.region}
            >
              <SelectTrigger className="h-11 w-full rounded-lg border-border bg-background px-3">
                <SelectValue />
              </SelectTrigger>
              <SelectContent align="start" className="min-w-56">
                {REGION_OPTIONS.map((region) => (
                  <SelectItem key={region} value={region}>
                    {regionLabel(region)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-2">
            <Label className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              <Languages className="size-3.5" />
              Language
            </Label>
            <Select
              disabled={isLoading}
              onValueChange={(language) => update({ language })}
              value={value.language}
            >
              <SelectTrigger className="h-11 w-full rounded-lg border-border bg-background px-3">
                <SelectValue />
              </SelectTrigger>
              <SelectContent align="start">
                {LANGUAGE_OPTIONS.map((language) => (
                  <SelectItem key={language.value} value={language.value}>
                    {language.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
      </div>

      <div className="mt-5 grid gap-4 border-t border-border/70 pt-5 lg:grid-cols-[1fr_1fr_auto] lg:items-end">
        <SliderField
          disabled={isLoading}
          label="Max channels"
          max={25}
          min={1}
          onChange={(maxResults) => update({ maxResults })}
          value={value.maxResults}
        />
        <SliderField
          disabled={isLoading}
          label="Recent videos"
          max={10}
          min={5}
          onChange={(recentVideos) => update({ recentVideos })}
          value={value.recentVideos}
        />
        <Button
          className="h-11 rounded-lg px-5 shadow-[0_12px_34px_-18px_oklch(0.18_0.02_250)]"
          disabled={isLoading || !value.keyword.trim()}
          type="submit"
        >
          {isLoading ? <Spinner className="size-4" /> : <SlidersHorizontal className="size-4" />}
          Discover Influencers
          <ArrowRight className="size-4" />
        </Button>
      </div>
    </form>
  );
}

type SliderFieldProps = {
  disabled: boolean;
  label: string;
  max: number;
  min: number;
  onChange: (value: number) => void;
  value: number;
};

function SliderField({ disabled, label, max, min, onChange, value }: SliderFieldProps) {
  return (
    <div className={cn("space-y-3 rounded-lg border border-border/70 bg-background p-4", disabled && "opacity-70")}>
      <div className="flex items-center justify-between gap-3">
        <Label className="text-sm font-medium">{label}</Label>
        <span className="rounded-full border border-border bg-card px-2.5 py-1 text-xs font-semibold tabular-nums text-foreground">
          {value}
        </span>
      </div>
      <Slider
        aria-label={label}
        disabled={disabled}
        max={max}
        min={min}
        onValueChange={(next) => onChange(next[0] ?? value)}
        step={1}
        value={[value]}
      />
      <div className="flex items-center justify-between text-xs tabular-nums text-muted-foreground">
        <span>{min}</span>
        <span>{max}</span>
      </div>
    </div>
  );
}
