import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useRestTimer } from "./useRestTimer";

describe("useRestTimer", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-23T12:00:00Z"));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("counts down accurately, supports +30s / -15s, pause/resume, and finishes at zero", () => {
    const { result } = renderHook(() => useRestTimer());

    act(() => {
      result.current.start(90, "Barbell Bench Press");
    });

    expect(result.current.isActive).toBe(true);
    expect(result.current.remainingSeconds).toBe(90);
    expect(result.current.label).toBe("Barbell Bench Press");

    // Advance 10 seconds
    act(() => {
      vi.advanceTimersByTime(10_000);
    });
    expect(result.current.remainingSeconds).toBe(80);

    // Adjust +30s and -15s
    act(() => {
      result.current.adjust(30);
    });
    expect(result.current.remainingSeconds).toBe(110);

    act(() => {
      result.current.adjust(-15);
    });
    expect(result.current.remainingSeconds).toBe(95);

    // Pause should freeze countdown even as clock advances
    act(() => {
      result.current.pause();
    });
    expect(result.current.isPaused).toBe(true);
    act(() => {
      vi.advanceTimersByTime(20_000);
    });
    expect(result.current.remainingSeconds).toBe(95);

    // Resume and fast-forward past remaining time (simulating mobile screen lock)
    act(() => {
      result.current.resume();
    });
    expect(result.current.isPaused).toBe(false);

    act(() => {
      vi.advanceTimersByTime(96_000);
    });
    expect(result.current.remainingSeconds).toBe(0);
    expect(result.current.isActive).toBe(false);
    expect(result.current.isFinished).toBe(true);
  });

  it("skips active rest without triggering completion state", () => {
    const { result } = renderHook(() => useRestTimer());

    act(() => {
      result.current.start(120, "Back Squat");
    });
    expect(result.current.isActive).toBe(true);

    act(() => {
      result.current.skip();
    });

    expect(result.current.isActive).toBe(false);
    expect(result.current.isFinished).toBe(false);
    expect(result.current.remainingSeconds).toBe(0);
  });
});
