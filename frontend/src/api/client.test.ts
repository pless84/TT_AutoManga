import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api, ApiError, errorDetail, isAbort, withQuery } from './client';
import { AUTH_REQUIRED_EVENT, installFetchGuard } from '../auth';

const fail = (p: Promise<unknown>) => p.then(
  () => { throw new Error("expected a rejection"); },
  (e: unknown) => e as ApiError,
);

const jsonRes = (body: unknown, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
});

describe('api client', () => {
  let fetchMock: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    fetchMock = vi.fn(async () => jsonRes({ ok: 1 }));
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => { vi.unstubAllGlobals(); });

  it('parses JSON and sends a JSON body with its content type', async () => {
    const data = await api.post<{ ok: number }>('/api/x', { json: { a: 1 } });
    expect(data).toEqual({ ok: 1 });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe('/api/x');
    expect(init.method).toBe('POST');
    expect(init.headers).toEqual({ 'Content-Type': 'application/json' });
    expect(init.body).toBe('{"a":1}');
  });

  it('a plain GET sends no headers or body', async () => {
    await api.get('/api/y');
    const [, init] = fetchMock.mock.calls[0];
    expect(init).toEqual({ method: 'GET' });
  });

  it('appends the query, dropping null/undefined, keeping an existing ?', async () => {
    await api.get('/api/z', { query: { a: 1, b: undefined, c: null, d: 'x y', e: true } });
    expect(fetchMock.mock.calls[0][0]).toBe('/api/z?a=1&d=x+y&e=true');
    expect(withQuery('/p?q=1', { r: 2 })).toBe('/p?q=1&r=2');
    expect(withQuery('/p', { r: undefined })).toBe('/p');
  });

  it('sends a FormData body untouched, without a content type', async () => {
    const form = new FormData();
    form.append('f', 'v');
    await api.post('/api/up', { form });
    const [, init] = fetchMock.mock.calls[0];
    expect(init.body).toBe(form);
    expect(init.headers).toBeUndefined();
  });

  it('a non-2xx status throws ApiError with status, detail and body', async () => {
    fetchMock.mockResolvedValueOnce(jsonRes({ detail: 'script is busy', extra: 7 }, 409));
    const err = await fail(api.put('/api/s', { json: {} }));
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(409);
    expect(err.message).toBe('script is busy');
    expect(err.detail).toBe('script is busy');
    expect(err.body).toEqual({ detail: 'script is busy', extra: 7 });
  });

  it('a 422 detail list becomes one line', async () => {
    fetchMock.mockResolvedValueOnce(jsonRes({ detail: [
      { loc: ['body', 'training', 'host'], msg: 'Value error, bad host' },
      { loc: ['body', 'steps'], msg: 'too small' },
    ] }, 422));
    const err = await fail(api.post('/api/s'));
    expect(err.message).toBe('training.host: bad host; steps: too small');
  });

  it('a body without detail (or not JSON) reads "HTTP <status>"', async () => {
    fetchMock.mockResolvedValueOnce(new Response('<html>oops</html>', { status: 502 }));
    const err = await fail(api.get('/api/s'));
    expect(err.message).toBe('HTTP 502');
    expect(err.body).toBe('<html>oops</html>');
    expect(errorDetail(null, 500)).toBe('HTTP 500');
    expect(errorDetail({ detail: '' }, 404)).toBe('HTTP 404');
  });

  it('an empty 2xx body is null', async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    expect(await api.del('/api/s')).toBeNull();
  });

  it('passes the signal on; an abort rejects with an AbortError', async () => {
    fetchMock.mockImplementationOnce((_url: string, init: RequestInit) => new Promise((_, reject) => {
      init.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
    }));
    const ctl = new AbortController();
    const p = api.get('/api/slow', { signal: ctl.signal });
    ctl.abort();
    const err = await fail(p);
    expect(isAbort(err)).toBe(true);
    expect(err).not.toBeInstanceOf(ApiError);
  });

  it('raw returns the response unchecked; blob throws on an error status', async () => {
    fetchMock.mockResolvedValueOnce(new Response('x', { status: 500 }));
    const res = await api.raw('GET', '/api/r');
    expect(res.status).toBe(500);
    fetchMock.mockResolvedValueOnce(jsonRes({ detail: 'no page' }, 404));
    const err = await fail(api.blob('/api/p.png'));
    expect(err).toBeInstanceOf(ApiError);
    expect(err.message).toBe('no page');
  });
});

describe('api client and the 401 guard', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('a 401 from /api/* fires AUTH_REQUIRED_EVENT and still throws ApiError', async () => {
    // the guard wraps window.fetch once; the client must call it at request time
    const original = window.fetch;
    window.fetch = vi.fn(async () => jsonRes({ detail: 'authentication required' }, 401)) as typeof fetch;
    try {
      installFetchGuard();
      const seen = vi.fn();
      window.addEventListener(AUTH_REQUIRED_EVENT, seen);
      const err = await fail(api.get('/api/projects/'));
      window.removeEventListener(AUTH_REQUIRED_EVENT, seen);
      expect(seen).toHaveBeenCalledTimes(1);
      expect(err).toBeInstanceOf(ApiError);
      expect(err.status).toBe(401);
      expect(err.message).toBe('authentication required');
    } finally {
      window.fetch = original;
    }
  });
});
