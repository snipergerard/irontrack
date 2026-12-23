import { useCallback, useEffect, useState } from "react";

export interface RestTimerState {
  isActive: boolean;
  isPaused: boolean;
  isFinished: boolean;
  remainingSeconds: number;
  totalSeconds: number;
  label: string;
}

export interface UseRestTimerReturn extends RestTimerState {
  start: (durationSeconds: number, label?: string) => void;
  pause: () => void;
  resume: () => void;
  adjust: (deltaSeconds: number) => void;
  skip: () => void;
  dismissFinished: () => void;
}

/**
 * Timestamp-anchored rest countdown timer so backgrounded mobile tabs
 * and locked gym screens never cause timer drift.
 */
export function useRestTimer(nowProvider: () => number = () => Date.now()): UseRestTimerReturn {
  const [endTimeMs, setEndTimeMs] = useState<number | null>(null);
  const [pausedRemainingSeconds, setPausedRemainingSeconds] = useState<number>(0);
  const [remainingSeconds, setRemainingSeconds] = useState<number>(0);
  const [totalSeconds, setTotalSeconds] = useState<number>(0);
  const [isActive, setIsActive] = useState<boolean>(false);
  const [isPaused, setIsPaused] = useState<boolean>(false);
  const [isFinished, setIsFinished] = useState<boolean>(false);
  const [label, setLabel] = useState<string>("Rest");

  const start = useCallback(
    (durationSeconds: number, nextLabel = "Rest") => {
      const clamped = Math.max(5, Math.round(durationSeconds));
      setTotalSeconds(clamped);
      setRemainingSeconds(clamped);
      setPausedRemainingSeconds(clamped);
      setEndTimeMs(nowProvider() + clamped * 1000);
      setIsActive(true);
      setIsPaused(false);
      setIsFinished(false);
      setLabel(nextLabel);
    },
    [nowProvider]
  );

  const pause = useCallback(() => {
    if (!isActive || isPaused || endTimeMs === null) {
      return;
    }
    const left = Math.max(0, Math.ceil((endTimeMs - nowProvider()) / 1000));
    setRemainingSeconds(left);
    setPausedRemainingSeconds(left);
    setEndTimeMs(null);
    setIsPaused(true);
  }, [isActive, isPaused, endTimeMs, nowProvider]);

  const resume = useCallback(() => {
    if (!isActive || !isPaused) {
      return;
    }
    if (pausedRemainingSeconds <= 0) {
      setIsActive(false);
      setIsPaused(false);
      setIsFinished(true);
      return;
    }
    setEndTimeMs(nowProvider() + pausedRemainingSeconds * 1000);
    setIsPaused(false);
  }, [isActive, isPaused, pausedRemainingSeconds, nowProvider]);

  const adjust = useCallback(
    (deltaSeconds: number) => {
      if (!isActive) {
        return;
      }
      if (isPaused) {
        const next = Math.max(0, pausedRemainingSeconds + deltaSeconds);
        setPausedRemainingSeconds(next);
        setRemainingSeconds(next);
        setTotalSeconds((prev) => Math.max(prev, next));
        if (next === 0) {
          setIsActive(false);
          setIsPaused(false);
          setIsFinished(true);
        }
        return;
      }

      if (endTimeMs === null) {
        return;
      }
      const currentLeft = Math.max(0, Math.ceil((endTimeMs - nowProvider()) / 1000));
      const next = Math.max(0, currentLeft + deltaSeconds);
      if (next === 0) {
        setEndTimeMs(null);
        setRemainingSeconds(0);
        setIsActive(false);
        setIsPaused(false);
        setIsFinished(true);
        return;
      }
      setEndTimeMs(nowProvider() + next * 1000);
      setRemainingSeconds(next);
      setTotalSeconds((prev) => Math.max(prev, next));
    },
    [isActive, isPaused, pausedRemainingSeconds, endTimeMs, nowProvider]
  );

  const skip = useCallback(() => {
    setEndTimeMs(null);
    setRemainingSeconds(0);
    setPausedRemainingSeconds(0);
    setIsActive(false);
    setIsPaused(false);
    setIsFinished(false);
  }, []);

  const dismissFinished = useCallback(() => {
    setIsFinished(false);
  }, []);

  useEffect(() => {
    if (!isActive || isPaused || endTimeMs === null) {
      return;
    }

    const tick = (): void => {
      const left = Math.max(0, Math.ceil((endTimeMs - nowProvider()) / 1000));
      setRemainingSeconds(left);
      if (left <= 0) {
        setEndTimeMs(null);
        setIsActive(false);
        setIsPaused(false);
        setIsFinished(true);
      }
    };

    tick();
    const intervalId = window.setInterval(tick, 250);
    return () => {
      window.clearInterval(intervalId);
    };
  }, [isActive, isPaused, endTimeMs, nowProvider]);

  return {
    isActive,
    isPaused,
    isFinished,
    remainingSeconds,
    totalSeconds,
    label,
    start,
    pause,
    resume,
    adjust,
    skip,
    dismissFinished,
  };
}
