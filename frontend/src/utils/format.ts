import type { ProgressionAction } from "../types/api";

export function formatLabel(raw: string): string {
  return raw
    .replace(/_/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

export function formatCountdown(totalSeconds: number): string {
  const safe = Math.max(0, Math.floor(totalSeconds));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function formatShortDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return iso;
  }
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });
}

export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return iso;
  }
  return date.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function getTodayIsoDate(): string {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function progressionActionLabel(action: ProgressionAction): string {
  switch (action) {
    case "increase_weight":
      return "Add Load";
    case "increase_reps":
      return "Add Reps";
    case "reduce_or_consolidate":
      return "Consolidate";
    case "insufficient_data":
      return "Baseline";
  }
}

export function progressionBadgeClass(action: ProgressionAction): string {
  switch (action) {
    case "increase_weight":
      return "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";
    case "increase_reps":
      return "bg-sky-500/15 text-sky-300 border-sky-500/30";
    case "reduce_or_consolidate":
      return "bg-amber-500/15 text-amber-300 border-amber-500/30";
    case "insufficient_data":
      return "bg-zinc-700/40 text-zinc-300 border-zinc-600/50";
  }
}
