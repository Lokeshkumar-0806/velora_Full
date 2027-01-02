// Vercel sends uploads directly to Render. Local development uses the Vite proxy.
export const API_ORIGIN = (import.meta.env.VITE_API_ORIGIN || "").replace(/\/+$/, "");
const BASE = API_ORIGIN + "/api";

// Fields are declared, not constructor parameter properties: tsconfig sets
// erasableSyntaxOnly, which rejects `constructor(readonly status: number)`.
export class ApiError extends Error {
  status: number;
  body: unknown;

  constructor(status: number, body: unknown) {
    super(`request failed with ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
  }
}

// Only repeat safe reads while the Render instance starts.
export async function startupRead(path: string): Promise<Response> {
  // Fast gateway errors can exhaust six attempts before Render starts.
  // Keep the previous worst-case budget (6 × 10 s + 15 s of backoff).
  const deadline = performance.now() + 75_000;
  for (let delay = 1000; ; delay = Math.min(delay + 1000, 5000)) {
    const remaining = Math.ceil(deadline - performance.now());
    if (remaining <= 0) break;
    try {
      const res = await fetch(BASE + path, {
        cache: "no-store", signal: AbortSignal.timeout(Math.min(10_000, remaining)),
      });
      if (res.ok) return res;
      if (![502, 503, 504].includes(res.status)) throw new ApiError(res.status, null);
    } catch (error) {
      if (error instanceof ApiError) throw error;
    }
    if (performance.now() + delay >= deadline) break;
    await new Promise(resolve => setTimeout(resolve, delay));
  }
  throw new Error("Piqpromo is temporarily unavailable. Please try again in a minute.");
}

type JsonBody = unknown;

// Cookie-session auth needs nothing here: the cookie rides same-origin fetches. Token sign-in
// (Clerk) registers getToken via configureAuthSession (lib/session) or setAuthTokenGetter.
export type TokenGetter = () => Promise<string | null | undefined>;
let getAuthToken: TokenGetter | null = null;
export function setAuthTokenGetter(getter: TokenGetter | null): void {
  getAuthToken = getter;
}

async function request<T>(method: string, path: string, body?: JsonBody, raw?: "blob"): Promise<T> {
  const headers: Record<string, string> = {};
  const isForm = typeof FormData !== "undefined" && body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  if (isForm && path === "/products") await startupRead("/health");
  const token = await getAuthToken?.();
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body),
  }).catch((error: unknown) => {
    if (isForm) throw new Error("Upload interrupted. Check your library before retrying.");
    throw error;
  });

  // FastAPI reports request-validation failures as 422 with a {detail: [...]} body.
  if (!res.ok) {
    const errBody = await res.json().catch(() => null);
    throw new ApiError(res.status, errBody);
  }

  if (raw === "blob") return (await res.blob()) as T;
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

// The response type is yours to declare: nothing infers across the Python boundary, so a
// TS interface here mirrors the endpoint's Pydantic model by hand — keep the two in sync.
export const apiGet = <T>(path: string) => request<T>("GET", path);
export const apiPost = <T>(path: string, body?: JsonBody) => request<T>("POST", path, body ?? null);
export const apiPut = <T>(path: string, body?: JsonBody) => request<T>("PUT", path, body ?? null);
export const apiPatch = <T>(path: string, body?: JsonBody) =>
  request<T>("PATCH", path, body ?? null);
export const apiDelete = <T>(path: string) => request<T>("DELETE", path);
export const apiUpload = <T>(path: string, form: FormData) => request<T>("POST", path, form);
export const apiBlob = (path: string) => request<Blob>("GET", path, undefined, "blob");

/** Readable message from an ApiError body ({detail: string | [{msg}]}) */
export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    const d = (e.body as { detail?: unknown } | null)?.detail;
    if (typeof d === "string") return d;
    if (Array.isArray(d) && d[0]?.msg) return String(d[0].msg);
    return `Request failed (${e.status})`;
  }
  return e instanceof Error ? e.message : "Something went wrong";
}
