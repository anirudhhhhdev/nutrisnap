import { isAwake, isProxyTimeout, markAnswered, track, wake } from "./server";

const TOKEN_KEY = "nutrisnap.token";

export class ApiError extends Error {
  status: number;
  retryAfter: number | null;
  constructor(status: number, message: string, retryAfter: number | null = null) {
    super(message);
    this.status = status;
    this.retryAfter = retryAfter;
  }
}

export const tokenStore = {
  get: () => {
    try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
  },
  set: (t: string | null) => {
    try {
      if (t) localStorage.setItem(TOKEN_KEY, t);
      else localStorage.removeItem(TOKEN_KEY);
    } catch { /* storage is blocked: the session lasts until the tab closes */ }
  },
};

function headersFor(init?: HeadersInit): Headers {
  const headers = new Headers(init);
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return headers;
}

function toError(status: number, data: unknown, retryAfter: string | null): ApiError {
  const detail = (data as { detail?: unknown } | null)?.detail;
  const msg = typeof detail === "string" ? detail
    : Array.isArray(detail) ? detail.map((d: { msg?: string }) => (d.msg ?? "").replace(/^Value error, /, "")).join(", ")
    : status === 429 ? "You're going a bit fast. Please wait a moment and try again."
    : isProxyTimeout(status) ? "The server didn't answer in time. Please try again."
    : `Request failed (${status})`;
  if (status === 401) tokenStore.set(null);
  const retry = Number(retryAfter);
  return new ApiError(status, msg, Number.isFinite(retry) && retry > 0 ? retry : null);
}

/** fetch(), but if the server was asleep and the proxy gave up, wait until it is up and try once more.
 *  A request that never reached a running server changed nothing, so repeating it is safe. */
async function fetchAwake(path: string, init: RequestInit): Promise<Response> {
  const wasAwake = isAwake();
  try {
    const res = await fetch(path, init);
    if (!isProxyTimeout(res.status)) { markAnswered(); return res; }
    if (wasAwake) return res;
  } catch (e) {
    if (wasAwake || init.signal?.aborted) throw e;
  }
  await wake();
  const res = await fetch(path, init);
  if (!isProxyTimeout(res.status)) markAnswered();
  return res;
}

export async function api<T = unknown>(path: string, opts: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, ...init } = opts;
  const headers = headersFor(init.headers);
  let body = init.body;
  if (json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(json);
  }
  const res = await track(() => fetchAwake(path, { ...init, headers, body }));
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw toError(res.status, data, res.headers.get("Retry-After"));
  return data as T;
}

/** Downloads a file from an endpoint that needs the token. */
export async function download(path: string, filename: string): Promise<void> {
  const res = await track(() => fetchAwake(path, { headers: headersFor() }));
  if (!res.ok) throw toError(res.status, await res.json().catch(() => ({})), res.headers.get("Retry-After"));
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url; a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Uploads a photo. XMLHttpRequest, because fetch can't tell when the upload itself has finished. */
export async function upload<T>(path: string, form: FormData, onUploaded: () => void): Promise<T> {
  if (!isAwake()) await wake();
  return track(() => new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", path);
    headersFor().forEach((v, k) => xhr.setRequestHeader(k, v));
    xhr.upload.onload = onUploaded;
    xhr.onerror = () => reject(new Error("network"));
    xhr.onload = () => {
      let data: unknown = {};
      try { data = JSON.parse(xhr.responseText); } catch { /* not JSON: an error page from the proxy */ }
      if (xhr.status >= 200 && xhr.status < 300) { markAnswered(); resolve(data as T); }
      else reject(toError(xhr.status, data, xhr.getResponseHeader("Retry-After")));
    };
    xhr.send(form);
  }));
}
