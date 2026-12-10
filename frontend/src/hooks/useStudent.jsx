/*
  Which student is using the app right now.

  Only the chosen profile (id, name, year group) is remembered on the
  device, so the app opens on the right profile next time. Answers, marks
  and anything else always stay on the server.
*/
import { createContext, useContext, useState } from "react";

const STORAGE_KEY = "smartSats.student";
const StudentContext = createContext(null);

function loadSavedStudent() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    return saved?.id ? { id: saved.id, name: saved.name, year_group: saved.year_group } : null;
  } catch {
    return null;
  }
}

export function StudentProvider({ children }) {
  const [student, setStudent] = useState(loadSavedStudent);

  function selectStudent(profile) {
    const chosen = { id: profile.id, name: profile.name, year_group: profile.year_group };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(chosen));
    setStudent(chosen);
  }

  function clearStudent() {
    localStorage.removeItem(STORAGE_KEY);
    setStudent(null);
  }

  return (
    <StudentContext.Provider value={{ student, selectStudent, clearStudent }}>
      {children}
    </StudentContext.Provider>
  );
}

export default function useStudent() {
  return useContext(StudentContext);
}
