/*
  Render the whole app at an address, optionally with a profile already chosen.
  The API is mocked in each test file with vi.mock(...).
*/
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "../App";
import { StudentProvider } from "../hooks/useStudent";

export const SAM = { id: "11111111-1111-1111-1111-111111111111", name: "Sam", year_group: 5 };

export function renderApp(path, { student = null } = {}) {
  localStorage.clear();
  if (student) {
    localStorage.setItem("smartSats.student", JSON.stringify(student));
  }
  return render(
    <MemoryRouter initialEntries={[path]}>
      <StudentProvider>
        <App />
      </StudentProvider>
    </MemoryRouter>
  );
}
