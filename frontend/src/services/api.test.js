import { afterEach, describe, expect, it, vi } from "vitest";
import api, { getErrorMessage } from "./api";

describe("getErrorMessage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("uses the backend's own message when there is one", () => {
    const error = { response: { status: 404, data: { detail: "Student not found." } } };

    expect(getErrorMessage(error)).toBe("Student not found.");
  });

  it("explains invalid input without showing technical details", () => {
    const error = { response: { status: 422, data: { detail: [{ loc: ["body"], msg: "field required" }] } } };

    expect(getErrorMessage(error)).toMatch(/isn't quite right/);
  });

  it("explains server problems", () => {
    expect(getErrorMessage({ response: { status: 500, data: {} } })).toMatch(/on our side/);
  });

  it("explains when the device is offline", () => {
    vi.stubGlobal("navigator", { onLine: false });

    expect(getErrorMessage({ message: "Network Error" })).toMatch(/offline/);
  });

  it("explains a slow reply", () => {
    vi.stubGlobal("navigator", { onLine: true });

    expect(getErrorMessage({ code: "ECONNABORTED" })).toMatch(/long time/);
  });

  it("explains when the server cannot be reached", () => {
    vi.stubGlobal("navigator", { onLine: true });

    expect(getErrorMessage({ message: "Network Error" })).toMatch(/couldn't reach/);
  });
});

describe("api client", () => {
  it("sends every call to /api, which Vite forwards to FastAPI", () => {
    expect(api.defaults.baseURL).toBe("/api");
  });
});
