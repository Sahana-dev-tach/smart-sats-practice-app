import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { listAllPapers } from "../../services/api";
import { setAdminToken } from "../../services/adminToken";
import { SAM, renderApp } from "../../test/renderApp";

vi.mock("../../services/api", () => ({
  listAllPapers: vi.fn(),
  uploadPaper: vi.fn(),
  getAdminErrorMessage: vi.fn((error) => error?.message || "Something went wrong."),
  getErrorMessage: vi.fn(() => "Something went wrong."),
}));

const PAPER = {
  paper_id: "paper-1",
  title: "2025 KS2 Maths Paper 1",
  subject: "Maths",
  year: 2025,
  paper_number: 1,
  verification_status: "pending_review",
  created_at: "2026-12-01T10:00:00Z",
  question_count: 26,
  questions_by_status: { pending_review: 10, verified: 14, rejected: 1, published: 1 },
  mark_schemes_verified: 12,
  can_publish: false,
  blocker_count: 23,
};

describe("AdminPapersPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    sessionStorage.clear();
  });

  it("asks for the admin token first, without needing a profile", async () => {
    listAllPapers.mockResolvedValue([PAPER]);
    renderApp("/admin/papers");
    const user = userEvent.setup();

    expect(screen.getByRole("heading", { name: "Admin sign in" })).toBeInTheDocument();
    expect(listAllPapers).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText("Admin token"), "the-admin-token");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("heading", { name: "Papers" })).toBeInTheDocument();
    expect(sessionStorage.getItem("smartSats.adminToken")).toBe("the-admin-token");
  });

  it("refuses a wrong token and forgets it", async () => {
    listAllPapers.mockRejectedValue(new Error("The admin token was not accepted. Sign out and enter it again."));
    renderApp("/admin/papers");
    const user = userEvent.setup();

    await user.type(screen.getByLabelText("Admin token"), "wrong");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/not accepted/);
    expect(sessionStorage.getItem("smartSats.adminToken")).toBeNull();
  });

  it("lists every paper with its review status", async () => {
    setAdminToken("the-admin-token");
    listAllPapers.mockResolvedValue([
      PAPER,
      { ...PAPER, paper_id: "paper-2", title: "Sample Paper", verification_status: "published", blocker_count: 0 },
    ]);
    renderApp("/admin/papers");

    const link = await screen.findByRole("link", { name: /2025 KS2 Maths Paper 1/ });
    expect(link).toHaveAttribute("href", "/admin/papers/paper-1");
    expect(within(link).getByText(/Maths · 2025 · Paper 1 · Uploaded 1 December 2026/)).toBeInTheDocument();
    expect(within(link).getByText("In review")).toBeInTheDocument();
    expect(within(link).getByText("23 blockers")).toBeInTheDocument();
    // 26 questions, 1 rejected: 25 count; 14 verified + 1 published.
    expect(within(link).getByText("15 / 25 questions verified")).toBeInTheDocument();
    expect(within(link).getByText("12 / 25 answer keys verified")).toBeInTheDocument();

    const published = screen.getByRole("link", { name: /Sample Paper/ });
    expect(within(published).getByText("Published")).toBeInTheDocument();
  });

  it("signs out", async () => {
    setAdminToken("the-admin-token");
    listAllPapers.mockResolvedValue([]);
    renderApp("/admin/papers");
    const user = userEvent.setup();

    expect(await screen.findByText(/no papers have been uploaded/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Sign out" }));

    expect(screen.getByRole("heading", { name: "Admin sign in" })).toBeInTheDocument();
    expect(sessionStorage.getItem("smartSats.adminToken")).toBeNull();
  });

  it("does not show the children's navigation or profile", async () => {
    setAdminToken("the-admin-token");
    listAllPapers.mockResolvedValue([]);
    renderApp("/admin/papers", { student: SAM });

    await screen.findByRole("heading", { name: "Papers" });
    expect(screen.queryByRole("navigation", { name: "Main" })).not.toBeInTheDocument();
    expect(screen.queryByText("Sam")).not.toBeInTheDocument();
  });
});
