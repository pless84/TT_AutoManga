/** The one HTTP client for the backend's JSON API.

    Calls go through the global fetch() at call time, so the 401 guard from
    auth.ts (installFetchGuard: a 401 from /api/* outside /api/auth/ fires
    AUTH_REQUIRED_EVENT and the session-expired overlay) applies to every
    request without anything here. The session is a same-origin cookie, so
    nothing needs to be attached. */

/** A non-2xx response. `message` is the FastAPI detail as one line (see
    errorDetail); `body` is the parsed body, for endpoints that put more in it.
    Its `name` stays "Error", so String(err) reads "Error: <detail>" like the
    plain Errors the call sites threw before. */
export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;
  readonly body: unknown;

  constructor(status: number, body: unknown) {
    super(errorDetail(body, status));
    this.status = status;
    this.body = body;
    this.detail = body && typeof body === 'object' && 'detail' in body
      ? (body as { detail: unknown }).detail : undefined;
  }
}

/** A FastAPI error body as one line: {detail: "..."} or a 422's [{loc, msg}];
    anything else is "HTTP <status>". */
export function errorDetail(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === 'string' && detail) return detail;
  if (Array.isArray(detail)) {
    return detail.map((d: { loc?: unknown[]; msg?: string }) =>
      `${(d?.loc || []).slice(1).join('.')}: ${String(d?.msg || '').replace(/^Value error, /, '')}`).join('; ');
  }
  return `HTTP ${status}`;
}

export type Query = Record<string, string | number | boolean | null | undefined>;

export interface RequestOptions {
  /** Sent as the JSON body (Content-Type: application/json). */
  json?: unknown;
  /** Sent as a multipart body (the browser sets the boundary). */
  form?: FormData;
  /** Appended as ?key=value; null/undefined values are left out. */
  query?: Query;
  signal?: AbortSignal;
  headers?: Record<string, string>;
  cache?: RequestCache;
}

/** `url` with `query` appended (keeps a query string the url already has). */
export function withQuery(url: string, query?: Query): string {
  if (!query) return url;
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(query)) {
    if (v !== undefined && v !== null) params.append(k, String(v));
  }
  const qs = params.toString();
  if (!qs) return url;
  return url + (url.includes('?') ? '&' : '?') + qs;
}

function init(method: string, opts: RequestOptions): RequestInit {
  const headers: Record<string, string> = { ...(opts.headers || {}) };
  let body: BodyInit | undefined;
  if (opts.json !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(opts.json);
  } else if (opts.form) {
    body = opts.form;
  }
  const out: RequestInit = { method };
  if (Object.keys(headers).length) out.headers = headers;
  if (body !== undefined) out.body = body;
  if (opts.signal) out.signal = opts.signal;
  if (opts.cache) out.cache = opts.cache;
  return out;
}

/** The body as JSON; empty → null, not JSON → the text. */
async function parse(res: Response): Promise<unknown> {
  const text = await res.text();
  if (!text) return null;
  try { return JSON.parse(text); } catch { return text; }
}

/** The raw Response, status unchecked: for blobs/PNGs, downloads and callers
    that branch on the status themselves. */
function raw(method: string, url: string, opts: RequestOptions = {}): Promise<Response> {
  return fetch(withQuery(url, opts.query), init(method, opts));
}

/** The parsed JSON body; throws ApiError on a non-2xx status. An aborted
    signal rejects with the fetch's AbortError, as fetch() does. */
async function request<T>(method: string, url: string, opts: RequestOptions = {}): Promise<T> {
  const res = await raw(method, url, opts);
  const body = await parse(res);
  if (!res.ok) throw new ApiError(res.status, body);
  return body as T;
}

/** The body as a Blob; throws ApiError on a non-2xx status. */
async function blob(url: string, opts: RequestOptions = {}): Promise<Blob> {
  const res = await raw('GET', url, opts);
  if (!res.ok) throw new ApiError(res.status, await parse(res).catch(() => null));
  return res.blob();
}

export const api = {
  get: <T = unknown>(url: string, opts?: RequestOptions) => request<T>('GET', url, opts),
  post: <T = unknown>(url: string, opts?: RequestOptions) => request<T>('POST', url, opts),
  put: <T = unknown>(url: string, opts?: RequestOptions) => request<T>('PUT', url, opts),
  patch: <T = unknown>(url: string, opts?: RequestOptions) => request<T>('PATCH', url, opts),
  del: <T = unknown>(url: string, opts?: RequestOptions) => request<T>('DELETE', url, opts),
  blob,
  raw,
};

/** An error's message for the UI. An ApiError whose body carries a string
    `error` (the generate endpoints' {success: false, error}) gives that,
    else its detail line; other errors their message. */
export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    const error = (e.body as { error?: unknown } | null)?.error;
    if (typeof error === 'string' && error) return error;
  }
  return e instanceof Error ? e.message : String(e);
}

/** Abort errors (a superseded request) are not failures worth showing. */
export function isAbort(e: unknown): boolean {
  return e instanceof DOMException ? e.name === 'AbortError' : (e as { name?: string } | null)?.name === 'AbortError';
}
