import { afterEach, describe, expect, it, vi } from "vitest";
import api, { getAdminErrorMessage, getErrorMessage, NOT_API_RESPONSE, rejectWebPages } from "./api";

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

  it("treats a web page from /api as an error, not as data", async () => {
    const page = { status: 200, headers: { "content-type": "text/html" }, data: "<!doctype html>" };

    const error = await rejectWebPages(page).catch((rejected) => rejected);

    expect(error.code).toBe(NOT_API_RESPONSE);
    expect(getErrorMessage(error)).toMatch(/couldn't reach/);
    expect(getAdminErrorMessage(error)).toMatch(/answered with a web page/);
  });

  it("passes JSON replies through unchanged", () => {
    const reply = { status: 200, headers: { "content-type": "application/json" }, data: [] };

    expect(rejectWebPages(reply)).toBe(reply);
  });
});
