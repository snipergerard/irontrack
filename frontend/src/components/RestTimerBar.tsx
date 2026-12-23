import { CheckCircle2, Pause, Play, SkipForward, Timer, X } from "lucide-react";
import type { UseRestTimerReturn } from "../hooks/useRestTimer";
import { formatCountdown } from "../utils/format";

export function RestTimerBar({ timer }: { timer: UseRestTimerReturn }): React.JSX.Element | null {
  if (!timer.isActive && !timer.isFinished) {
    return null;
  }

  if (timer.isFinished) {
    return (
      <div
        role="status"
        className="sticky top-2 z-30 flex items-center justify-between gap-3 rounded-2xl border border-emerald-400/50 bg-emerald-950/95 px-4 py-3 shadow-lg shadow-emerald-950/50 backdrop-blur"
      >
        <div className="flex items-center gap-2.5 min-w-0">
          <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-400" />
          <div className="min-w-0">
            <p className="text-sm font-semibold text-emerald-200 truncate">
              Rest Complete — Ready for Next Set
            </p>
            <p className="text-xs text-emerald-300/80 truncate">{timer.label}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={timer.dismissFinished}
          aria-label="Dismiss rest complete notification"
          className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-emerald-500/20 text-emerald-200 hover:bg-emerald-500/30"
        >
          <X className="h-5 w-5" />
        </button>
      </div>
    );
  }

  const progressPct =
    timer.totalSeconds > 0
      ? Math.min(100, Math.max(0, (timer.remainingSeconds / timer.totalSeconds) * 100))
      : 0;

  return (
    <div
      data-testid="rest-timer-bar"
      className="sticky top-2 z-30 rounded-2xl border border-emerald-500/40 bg-zinc-900/95 p-3.5 shadow-xl shadow-black/50 backdrop-blur space-y-2.5"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <Timer className="h-5 w-5 shrink-0 text-emerald-400" />
          <div className="min-w-0">
            <p className="text-xs uppercase tracking-wider text-zinc-400 truncate">
              Rest Timer · {timer.label}
            </p>
            <p className="text-2xl font-mono font-bold text-zinc-100 leading-tight">
              {formatCountdown(timer.remainingSeconds)}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            onClick={() => timer.adjust(-15)}
            className="h-11 px-2.5 rounded-xl bg-zinc-800 text-xs font-semibold text-zinc-200 hover:bg-zinc-700"
          >
            -15s
          </button>
          <button
            type="button"
            onClick={() => timer.adjust(30)}
            className="h-11 px-2.5 rounded-xl bg-zinc-800 text-xs font-semibold text-zinc-200 hover:bg-zinc-700"
          >
            +30s
          </button>
          <button
            type="button"
            onClick={timer.isPaused ? timer.resume : timer.pause}
            aria-label={timer.isPaused ? "Resume timer" : "Pause timer"}
            className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-500/20 text-emerald-300 hover:bg-emerald-500/30"
          >
            {timer.isPaused ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}
          </button>
          <button
            type="button"
            onClick={timer.skip}
            aria-label="Skip rest timer"
            className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-zinc-800 text-zinc-300 hover:bg-zinc-700"
          >
            <SkipForward className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-800">
        <div
          className="h-full bg-emerald-400 transition-all duration-200"
          style={{ width: `${progressPct}%` }}
        />
      </div>
    </div>
  );
}
