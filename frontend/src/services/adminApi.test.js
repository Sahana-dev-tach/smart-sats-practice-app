import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import api, {
  bulkVerifyQuestions,
  getAdminErrorMessage,
  getPublishBlockers,
  listAllPapers,
  listPublishedPapers,
} from "./api";
import { clearAdminToken, getAdminToken, setAdminToken } from "./adminToken";

describe("admin API calls", () => {
  beforeEach(() => {
    sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("send the admin token with every admin call", async () => {
    setAdminToken("  secret-token  ");
    const get = vi.spyOn(api, "get").mockResolvedValue({ data: [] });

    await listAllPapers();

    expect(get).toHaveBeenCalledWith("/papers", { headers: { "X-Admin-Token": "secret-token" } });
  });

  it("send only the selected question ids for bulk verifying", async () => {
    setAdminToken("secret-token");
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: {} });

    await bulkVerifyQuestions("paper-1", ["q1", "q3"]);

    expect(post).toHaveBeenCalledWith(
      "/papers/paper-1/questions/verify",
      { question_ids: ["q1", "q3"] },
      { headers: { "X-Admin-Token": "secret-token" } }
    );
  });

  it("never send the admin token with the children's calls", async () => {
    setAdminToken("secret-token");
    const get = vi.spyOn(api, "get").mockResolvedValue({ data: [] });

    await listPublishedPapers();

    expect(get).toHaveBeenCalledWith("/papers/published");
  });

  it("keep the token only for this tab", () => {
    setAdminToken("secret-token");
    expect(getAdminToken()).toBe("secret-token");
    expect(localStorage.getItem("smartSats.adminToken")).toBeNull();

    clearAdminToken();
    expect(getAdminToken()).toBe("");
  });
});

describe("getAdminErrorMessage", () => {
  it("explains a refused token", () => {
    expect(getAdminErrorMessage({ response: { status: 401, data: { detail: "A valid admin token is required." } } })).toMatch(
      /token was not accepted/
    );
  });

  it("shows the backend's exact message", () => {
    const error = { response: { status: 409, data: { detail: "Question 3 already exists in this paper." } } };

    expect(getAdminErrorMessage(error)).toBe("Question 3 already exists in this paper.");
  });

  it("shows every validation problem", () => {
    const error = { response: { status: 422, data: { detail: [{ loc: ["body", "marks"], msg: "must be at most 10" }] } } };

    expect(getAdminErrorMessage(error)).toBe("marks: must be at most 10");
  });

  it("reads the blockers of a refused publish", () => {
    const error = {
      response: {
        status: 409,
        data: { detail: { message: "The paper cannot be published yet.", blockers: ["Question 2 is not verified."] } },
      },
    };

    expect(getAdminErrorMessage(error)).toBe("The paper cannot be published yet.");
    expect(getPublishBlockers(error)).toEqual(["Question 2 is not verified."]);
    expect(getPublishBlockers({ response: { status: 500, data: {} } })).toEqual([]);
  });
});
