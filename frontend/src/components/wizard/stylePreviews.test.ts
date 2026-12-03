import { afterEach, describe, expect, it, vi } from 'vitest';
import { PREVIEW_SEED, previewKey, previewPrompt, useStylePreviews } from './stylePreviews';

describe('previewPrompt', () => {
  it('uses the same scene for every style, in the chosen prompt format', () => {
    expect(previewPrompt('danbooru', ' noir comic ')).toBe(
      '1girl, solo, traveler, holding umbrella, paper umbrella, stone bridge, rain, river, full body, noir comic');
    expect(previewPrompt('prose', 'watercolor')).toMatch(/stone bridge in the rain.*Style: watercolor\.$/);
    expect(previewPrompt('danbooru', '')).not.toMatch(/,\s*$/);
  });
});

describe('previewKey', () => {
  it('separates models and formats, ignores case and spacing of the style', () => {
    expect(previewKey('m1', 'danbooru', ' Noir ')).toBe(previewKey('m1', 'danbooru', 'noir'));
    expect(previewKey('m1', 'danbooru', 'noir')).not.toBe(previewKey('m2', 'danbooru', 'noir'));
    expect(previewKey('m1', 'danbooru', 'noir')).not.toBe(previewKey('m1', 'prose', 'noir'));
  });
  it('adds a style\'s own steps/CFG, and only then (cached keys stay)', () => {
    expect(previewKey('m1', 'prose', 'noir', {})).toBe(previewKey('m1', 'prose', 'noir'));
    expect(previewKey('m1', 'prose', 'noir', { steps: 9, cfgScale: 1 })).not.toBe(previewKey('m1', 'prose', 'noir'));
    expect(previewKey('m1', 'prose', 'noir', { steps: 9, cfgScale: 1 }))
      .not.toBe(previewKey('m1', 'prose', 'noir', { steps: 28, cfgScale: 7 }));
  });
});

describe('draw', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); useStylePreviews.setState({ images: {}, pending: {}, errors: {} }); });

  it('sends one batch with a fixed seed and no injection, then stores each picture or error', async () => {
    vi.useFakeTimers();
    const calls: { url: string; body?: unknown }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      if (url === '/api/agent/generate-batch') return new Response(JSON.stringify({ job_id: 'j1', total: 2 }), { status: 202 });
      return new Response(JSON.stringify({
        status: 'done',
        items: [
          { index: 0, status: 'done', result: { assets: [{ url: '/api/assets/file/a1' }] } },
          { index: 1, status: 'error', error: 'SwarmUI: out of memory' },
        ],
      }));
    }));
    const p = useStylePreviews.getState().draw(
      [{ key: 'k1', prompt: 'p1' }, { key: 'k2', prompt: 'p2' }], { format: 'danbooru', projectId: 'proj' });
    expect(useStylePreviews.getState().pending).toEqual({ k1: true, k2: true });
    await vi.advanceTimersByTimeAsync(3000);
    await p;
    const body = calls[0].body as { project_id: string; jobs: Record<string, unknown>[] };
    expect(body.project_id).toBe('proj');
    expect(body.jobs[0]).toMatchObject({ prompt: 'p1', seed: PREVIEW_SEED, apply_to_panel: false, inject_characters: false });
    const s = useStylePreviews.getState();
    expect(s.images).toEqual({ k1: '/api/assets/file/a1' });
    expect(s.errors).toEqual({ k2: 'SwarmUI: out of memory' });
    expect(s.pending).toEqual({});
  });

  it('sends a job\'s own format, steps and CFG', async () => {
    const calls: { url: string; body?: unknown }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      return new Response(JSON.stringify({ detail: 'stop here' }), { status: 400 });
    }));
    await useStylePreviews.getState().draw([
      { key: 'k1', prompt: 'p1', model: 'ZImage/z', format: 'prose', steps: 9, cfgScale: 1 },
      { key: 'k2', prompt: 'p2' },
    ], { format: 'danbooru' });
    const jobs = (calls[0].body as { jobs: Record<string, unknown>[] }).jobs;
    expect(jobs[0]).toMatchObject({ model: 'ZImage/z', prompt_format: 'prose', steps: 9, cfg_scale: 1 });
    expect(jobs[1]).toMatchObject({ prompt_format: 'danbooru' });
    expect(jobs[1]).not.toHaveProperty('steps');
    expect(jobs[1]).not.toHaveProperty('cfg_scale');
  });

  it('marks every job failed when the batch is refused', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ detail: 'job 0: refused' }), { status: 400 })));
    await useStylePreviews.getState().draw([{ key: 'k1', prompt: 'p1' }], { format: 'prose' });
    expect(useStylePreviews.getState().errors).toEqual({ k1: 'job 0: refused' });
    expect(useStylePreviews.getState().pending).toEqual({});
  });
});

describe('characterPrompt', () => {
  it('draws one character alone, from their look, in the style', async () => {
    const { characterPrompt } = await import('./stylePreviews');
    expect(characterPrompt('danbooru', '1girl, red hair, ', 'anime coloring'))
      .toBe('1girl, red hair, solo, upper body, looking at viewer, simple background, anime coloring');
    expect(characterPrompt('prose', 'A tall woman with red hair', ''))
      .toBe('A tall woman with red hair. A single character, upper body, looking at the viewer, plain background, a single illustration.');
  });
});
