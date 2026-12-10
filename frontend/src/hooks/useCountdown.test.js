import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import useCountdown, { formatTimeLeft } from "./useCountdown";

describe("useCountdown", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-08T10:00:00Z"));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("counts down to the end time once a second", () => {
    const { result } = renderHook(() => useCountdown("2026-12-08T10:30:00Z"));
    expect(result.current).toBe(30 * 60);

    act(() => vi.advanceTimersByTime(5000));
    expect(result.current).toBe(30 * 60 - 5);
  });

  it("stops at zero", () => {
    const { result } = renderHook(() => useCountdown("2026-12-08T10:00:02Z"));

    act(() => vi.advanceTimersByTime(10000));
    expect(result.current).toBe(0);
  });

  it("returns null for an untimed paper", () => {
    const { result } = renderHook(() => useCountdown(null));
    expect(result.current).toBeNull();
  });
});

describe("formatTimeLeft", () => {
  it("shows minutes and seconds", () => {
    expect(formatTimeLeft(125)).toBe("2:05");
    expect(formatTimeLeft(1800)).toBe("30:00");
    expect(formatTimeLeft(0)).toBe("0:00");
  });
});
