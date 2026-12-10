/*
  The admin token for this browser tab.

  It is kept in sessionStorage, not localStorage: it is forgotten when the
  tab is closed, and it is never shared with a student's profile. The token
  only opens the admin screens; the backend checks it on every request.
*/

const STORAGE_KEY = "smartSats.adminToken";

export function getAdminToken() {
  try {
    return sessionStorage.getItem(STORAGE_KEY) || "";
  } catch {
    return "";
  }
}

export function setAdminToken(token) {
  sessionStorage.setItem(STORAGE_KEY, token.trim());
}

export function clearAdminToken() {
  sessionStorage.removeItem(STORAGE_KEY);
}
