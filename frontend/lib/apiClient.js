// Base fetch wrapper for the FastAPI backend.
// All backend calls go through here: base URL, auth header, JSON + FormData
// support, and consistent error handling (FastAPI errors are {"detail": ...}).

const BASE = process.env.NEXT_PUBLIC_BACKEND_API_URL || "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function unwrap(resp) {
  if (resp.ok) return resp.json();
  let detail = `${resp.status} ${resp.statusText}`;
  try {
    const body = await resp.json();
    if (body?.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
  } catch { /* non-JSON error body */ }
  throw new ApiError(detail, resp.status);
}

export async function apiGet(path, token) {
  const resp = await fetch(`${BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    cache: "no-store",
  });
  return unwrap(resp);
}

export async function apiPost(path, { json, formData, token, timeoutMs, signal } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (json) headers["Content-Type"] = "application/json";

  // Hard timeout so a wedged backend can never spin forever: the fetch is
  // aborted and surfaces as a normal, showable error.
  let timer = null;
  let timeoutSignal = signal;
  if (timeoutMs) {
    const ctrl = new AbortController();
    timer = setTimeout(() => ctrl.abort(new DOMException("timeout", "TimeoutError")), timeoutMs);
    if (signal) signal.addEventListener("abort", () => ctrl.abort(signal.reason));
    timeoutSignal = ctrl.signal;
  }

  try {
    const resp = await fetch(`${BASE}${path}`, {
      method: "POST",
      headers,
      body: json ? JSON.stringify(json) : formData,
      signal: timeoutSignal,
    });
    return await unwrap(resp);
  } catch (err) {
    if (err?.name === "AbortError" || err?.name === "TimeoutError") {
      throw new ApiError(
        signal?.aborted ? "Analysis cancelled." :
        "This is taking longer than expected — the local AI models may be busy. Try a slightly shorter recording.",
        0,
      );
    }
    throw err;
  } finally {
    if (timer) clearTimeout(timer);
  }
}

// The backend serves generated wavs at GET /audio/* (feedback + references);
// its response paths start with "output/..." which maps onto that mount.
export function audioUrl(serverRelativePath) {
  if (!serverRelativePath) return null;
  const clean = String(serverRelativePath).replace(/\\/g, "/");
  return `${BASE}/${clean.replace(/^output\//, "audio/")}`;
}

export const backendUrl = BASE;
