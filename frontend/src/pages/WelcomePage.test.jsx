import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createStudent, listStudents } from "../services/api";
import { renderApp } from "../test/renderApp";

vi.mock("../services/api", () => ({
  listStudents: vi.fn(),
  createStudent: vi.fn(),
  getErrorMessage: vi.fn(() => "We couldn't reach Smart SATs Practice. Please try again in a moment."),
}));
vi.mock("../services/dashboard", () => ({
  loadDashboard: vi.fn().mockResolvedValue({ inProgress: [], completedCount: 0, recentResults: [], weakTopics: [] }),
}));

const PROFILES = [
  { id: "a", name: "Amira", year_group: 4 },
  { id: "b", name: "Ben", year_group: 6 },
];

describe("WelcomePage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("lists the profiles", async () => {
    listStudents.mockResolvedValue(PROFILES);
    renderApp("/");

    expect(await screen.findByRole("button", { name: /amira/i })).toHaveTextContent("Year 4");
    expect(screen.getByRole("button", { name: /ben/i })).toHaveTextContent("Year 6");
  });

  it("choosing a profile opens their dashboard and remembers only the profile", async () => {
    listStudents.mockResolvedValue(PROFILES);
    renderApp("/");

    await userEvent.click(await screen.findByRole("button", { name: /ben/i }));

    expect(await screen.findByRole("heading", { name: "Hi, Ben!" })).toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem("smartSats.student"))).toEqual({ id: "b", name: "Ben", year_group: 6 });
  });

  it("shows the add-profile form straight away when there are no profiles", async () => {
    listStudents.mockResolvedValue([]);
    renderApp("/");

    expect(await screen.findByRole("heading", { name: /add a new profile/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /cancel/i })).not.toBeInTheDocument();
  });

  it("asks for a name and a year group before saving", async () => {
    listStudents.mockResolvedValue([]);
    renderApp("/");

    await userEvent.click(await screen.findByRole("button", { name: /add profile/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/type your first name/i);

    await userEvent.type(screen.getByLabelText(/your first name/i), "Cara");
    await userEvent.click(screen.getByRole("button", { name: /add profile/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/choose your year group/i);
    expect(createStudent).not.toHaveBeenCalled();
  });

  it("adds a profile and opens the new dashboard", async () => {
    listStudents.mockResolvedValue([]);
    createStudent.mockResolvedValue({ id: "c", name: "Cara", year_group: 5 });
    renderApp("/");

    await userEvent.type(await screen.findByLabelText(/your first name/i), "  Cara ");
    await userEvent.click(screen.getByRole("button", { name: "Year 5" }));
    await userEvent.click(screen.getByRole("button", { name: /add profile/i }));

    expect(createStudent).toHaveBeenCalledWith("Cara", 5);
    expect(await screen.findByRole("heading", { name: "Hi, Cara!" })).toBeInTheDocument();
  });

  it("explains when the backend refuses a name", async () => {
    listStudents.mockResolvedValue([]);
    createStudent.mockRejectedValue({ response: { status: 422, data: { detail: [] } } });
    renderApp("/");

    await userEvent.type(await screen.findByLabelText(/your first name/i), "sam@example.com");
    await userEvent.click(screen.getByRole("button", { name: "Year 4" }));
    await userEvent.click(screen.getByRole("button", { name: /add profile/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/letters only/i);
  });

  it("the add-profile form can be opened and cancelled when profiles exist", async () => {
    listStudents.mockResolvedValue(PROFILES);
    renderApp("/");

    await userEvent.click(await screen.findByRole("button", { name: /add a profile/i }));
    expect(screen.getByRole("heading", { name: /add a new profile/i })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /cancel/i }));
    expect(screen.queryByRole("heading", { name: /add a new profile/i })).not.toBeInTheDocument();
  });

  it("shows a friendly error and can try again", async () => {
    listStudents.mockRejectedValueOnce(new Error("Network Error")).mockResolvedValueOnce(PROFILES);
    renderApp("/");

    expect(await screen.findByRole("alert")).toHaveTextContent(/couldn't reach/i);
    await userEvent.click(screen.getByRole("button", { name: /try again/i }));

    expect(await screen.findByRole("button", { name: /amira/i })).toBeInTheDocument();
  });
});
