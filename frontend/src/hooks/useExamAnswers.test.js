import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { saveAnswer } from "../services/api";
import useExamAnswers, { SAVE_DELAY_MS } from "./useExamAnswers";

vi.mock("../services/api", () => ({
  saveAnswer: vi.fn(),
  getErrorMessage: vi.fn(() => "You're offline."),
}));

describe("useExamAnswers", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.clearAllMocks();
    saveAnswer.mockResolvedValue({});
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("starts with the answers saved on the server", () => {
    const { result } = renderHook(() => useExamAnswers("s1", { q1: "915" }));
    expect(result.current.answers).toEqual({ q1: "915" });
    expect(result.current.hasUnsaved).toBe(false);
  });

  it("saves once, shortly after the student stops typing", async () => {
    const { result } = renderHook(() => useExamAnswers("s1", {}));

    act(() => result.current.setAnswer("q1", "9"));
    act(() => result.current.setAnswer("q1", "91"));
    act(() => result.current.setAnswer("q1", "915"));
    expect(result.current.statuses.q1).toBe("unsaved");
    expect(saveAnswer).not.toHaveBeenCalled();

    await act(async () => vi.advanceTimersByTimeAsync(SAVE_DELAY_MS));

    expect(saveAnswer).toHaveBeenCalledTimes(1);
    expect(saveAnswer).toHaveBeenCalledWith("s1", "q1", "915");
    expect(result.current.statuses.q1).toBe("saved");
  });

  it("saves straight away with saveNow, and only once", async () => {
    const { result } = renderHook(() => useExamAnswers("s1", {}));

    act(() => result.current.setAnswer("q1", "336"));
    await act(async () => result.current.saveNow("q1"));
    await act(async () => vi.advanceTimersByTimeAsync(SAVE_DELAY_MS));

    expect(saveAnswer).toHaveBeenCalledTimes(1);
  });

  it("does not resend an answer the server already has", async () => {
    const { result } = renderHook(() => useExamAnswers("s1", { q1: "915" }));

    let allSaved;
    await act(async () => {
      allSaved = await result.current.saveAll();
    });

    expect(allSaved).toBe(true);
    expect(saveAnswer).not.toHaveBeenCalled();
  });

  it("reports answers that could not be saved", async () => {
    saveAnswer.mockRejectedValue(new Error("Network Error"));
    const { result } = renderHook(() => useExamAnswers("s1", {}));

    act(() => result.current.setAnswer("q1", "5/8"));
    let allSaved;
    await act(async () => {
      allSaved = await result.current.saveAll();
    });

    expect(allSaved).toBe(false);
    expect(result.current.statuses.q1).toBe("error");
    expect(result.current.saveError).toBe("You're offline.");
    expect(result.current.hasUnsaved).toBe(true);
  });

  it("can clear an answer", async () => {
    const { result } = renderHook(() => useExamAnswers("s1", { q1: "915" }));

    act(() => result.current.setAnswer("q1", ""));
    await act(async () => result.current.saveNow("q1"));

    expect(saveAnswer).toHaveBeenCalledWith("s1", "q1", "");
  });
});
