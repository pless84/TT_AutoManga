import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useComposerStore } from './composerStore';
import type { ComposerElement, ComposerPage } from '../types';

const box = (id: string, x = 10): ComposerElement => ({
  id, type: 'image-slot', x, y: 10, width: 30, height: 30,
  rotation: 0, zIndex: 0, locked: false, visible: true,
} as ComposerElement);

const page = (id: string, elements: ComposerElement[]): ComposerPage => ({
  id, name: id, templateId: 'blank', width: 600, height: 900, order: 0, elements,
});

const elementX = (id: string) =>
  useComposerStore.getState().pages[0].elements.find(e => e.id === id)!.x;

function load(pages: ComposerPage[], projectId = 'proj1') {
  useComposerStore.getState().loadProjectPages({ id: projectId, name: 'P', composerPages: pages }, 'base-1');
}

describe('composerStore undo history', () => {
  beforeEach(() => load([page('p1', [box('a')])]));

  it('records one undo step per drag gesture, however many moves it has', () => {
    const { commit, updateElement } = useComposerStore.getState();
    // what Canvas does: commit on the first real movement, then write updates
    commit();
    for (let x = 11; x <= 40; x++) updateElement('a', { x });
    expect(elementX('a')).toBe(40);
    expect(useComposerStore.getState()._past).toHaveLength(1);

    useComposerStore.getState().undo();
    expect(elementX('a')).toBe(10);
    expect(useComposerStore.getState()._past).toHaveLength(0);
    useComposerStore.getState().redo();
    expect(elementX('a')).toBe(40);
  });

  it('gives two gestures two steps', () => {
    const s = useComposerStore.getState();
    s.commit(); s.updateElement('a', { x: 20 });
    s.commit(); s.updateElement('a', { x: 30 });
    expect(useComposerStore.getState()._past).toHaveLength(2);
    useComposerStore.getState().undo();
    expect(elementX('a')).toBe(20);
  });

  describe('keyed commits', () => {
    beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(1_000_000); });
    afterEach(() => vi.useRealTimers());

    it('coalesce a burst on the same key into one step', () => {
      const s = useComposerStore.getState();
      for (let x = 11; x <= 15; x++) {
        s.commit('wheel:a');
        s.updateElement('a', { x });
        vi.advanceTimersByTime(100);
      }
      expect(useComposerStore.getState()._past).toHaveLength(1);
      useComposerStore.getState().undo();
      expect(elementX('a')).toBe(10);
    });

    it('start a new step after a pause or on another key', () => {
      const s = useComposerStore.getState();
      s.commit('wheel:a'); s.updateElement('a', { x: 11 });
      vi.advanceTimersByTime(600);
      s.commit('wheel:a'); s.updateElement('a', { x: 12 });
      s.commit('text:a'); s.updateElement('a', { x: 13 });
      expect(useComposerStore.getState()._past).toHaveLength(3);
    });
  });
});

describe('composerStore loading', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('loads a project and its base; a failed load says why and keeps the pages', async () => {
    load([page('p1', [box('a')])], 'proj-old');
    vi.stubGlobal('fetch', vi.fn(async () => new Response('{"detail":"project not found"}', { status: 404 })));
    await expect(useComposerStore.getState().loadProject('gone')).rejects.toThrow('project not found');
    expect(useComposerStore.getState().projectId).toBe('proj-old');

    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
      project: { id: 'proj-new', name: 'New', composerPages: [page('p9', [box('z')])] }, pagesBase: 'b9',
    }))));
    await useComposerStore.getState().loadProject('proj-new');
    const st = useComposerStore.getState();
    expect(st.projectId).toBe('proj-new');
    expect(st.pagesBase).toBe('b9');
    expect(st.pages[0].id).toBe('p9');
    expect(st.currentPageId).toBe('p9');
  });

  it('a page action records an undo step in the history slice', () => {
    load([page('p1', [box('a')])]);
    useComposerStore.getState().addPage('blank');
    expect(useComposerStore.getState().pages).toHaveLength(2);
    expect(useComposerStore.getState()._past).toHaveLength(1);
    useComposerStore.getState().undo();
    expect(useComposerStore.getState().pages).toHaveLength(1);
  });
});

describe('composerStore savePages', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('marks a conflict on 409 and stops saving until the pages are reloaded', async () => {
    load([page('p1', [box('a')])], 'proj-409');
    useComposerStore.getState().commit();
    useComposerStore.getState().updateElement('a', { x: 50 });

    const fetchMock = vi.fn(async () => new Response('{"detail":"conflict"}', { status: 409 }));
    vi.stubGlobal('fetch', fetchMock);

    await expect(useComposerStore.getState().savePages()).resolves.toBe('conflict');
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('/api/projects/proj-409/composer-pages');
    expect(init.method).toBe('PUT');
    expect(JSON.parse(init.body as string).base).toBe('base-1');
    expect(useComposerStore.getState().saveConflict).toBe(true);

    // further saves (autosave, forced) don't overwrite the other copy
    await expect(useComposerStore.getState().savePages({ force: true })).resolves.toBe('conflict');
    expect(fetchMock).toHaveBeenCalledTimes(1);

    // reloading the project's pages clears the conflict
    load([page('p1', [box('a')])], 'proj-409');
    expect(useComposerStore.getState().saveConflict).toBe(false);
  });

  it('stores the new base after a successful save', async () => {
    load([page('p1', [box('a')])], 'proj-ok');
    useComposerStore.getState().commit();
    useComposerStore.getState().updateElement('a', { x: 50 });
    vi.stubGlobal('fetch', vi.fn(async () =>
      new Response(JSON.stringify({ success: true, base: 'base-2' }), { status: 200 })));

    await expect(useComposerStore.getState().savePages()).resolves.toBe('saved');
    const st = useComposerStore.getState();
    expect(st.pagesBase).toBe('base-2');
    expect(st._savedPages).toBe(st.pages);
    // nothing changed since: the next autosave is skipped
    await expect(useComposerStore.getState().savePages()).resolves.toBe('skipped');
  });

  it('sends only the changed pages plus the order', async () => {
    load([page('p1', [box('a')]), page('p2', [box('b')]), page('p3', [box('c')])], 'proj-diff');
    useComposerStore.getState().commit();
    useComposerStore.getState().updateElement('a', { x: 50 });   // page p1 (current)
    const fetchMock = vi.fn(async () =>
      new Response(JSON.stringify({ success: true, base: 'base-2' }), { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);

    await expect(useComposerStore.getState().savePages()).resolves.toBe('saved');
    const body = JSON.parse((fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1].body as string);
    expect(body.pages).toBeUndefined();
    expect(body.changed.map((p: ComposerPage) => p.id)).toEqual(['p1']);
    expect(body.changed[0].elements[0].x).toBe(50);
    expect(body.order).toEqual(['p1', 'p2', 'p3']);
    expect(body.base).toBe('base-1');

    // a deleted page is just missing from the order; nothing else changed
    useComposerStore.setState(st => ({ pages: st.pages.filter(p => p.id !== 'p2') }));
    await expect(useComposerStore.getState().savePages()).resolves.toBe('saved');
    const body2 = JSON.parse((fetchMock.mock.calls[1] as unknown as [string, RequestInit])[1].body as string);
    expect(body2.changed).toEqual([]);
    expect(body2.order).toEqual(['p1', 'p3']);
    expect(body2.base).toBe('base-2');
  });

  it('sends every page when forced', async () => {
    load([page('p1', [box('a')]), page('p2', [box('b')])], 'proj-force');
    const fetchMock = vi.fn(async () =>
      new Response(JSON.stringify({ success: true, base: 'b' }), { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);
    await expect(useComposerStore.getState().savePages({ force: true })).resolves.toBe('saved');
    const body = JSON.parse((fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1].body as string);
    expect(body.pages.map((p: ComposerPage) => p.id)).toEqual(['p1', 'p2']);
    expect(body.order).toBeUndefined();
  });

  it('saves every page while the server has none (the blank placeholder)', async () => {
    load([], 'proj-empty');                       // a client-only blank page
    const fetchMock = vi.fn(async () =>
      new Response(JSON.stringify({ success: true, base: 'b2' }), { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);
    const blank = useComposerStore.getState().pages[0];
    useComposerStore.setState(st => ({ pages: [...st.pages, page('p2', [])] }));
    await expect(useComposerStore.getState().savePages()).resolves.toBe('saved');
    const body = JSON.parse((fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1].body as string);
    expect(body.pages.map((p: ComposerPage) => p.id)).toEqual([blank.id, 'p2']);
    // once saved, the server has them: back to partial saves
    useComposerStore.setState(st => ({ pages: [...st.pages, page('p3', [])] }));
    await useComposerStore.getState().savePages();
    const body2 = JSON.parse((fetchMock.mock.calls[1] as unknown as [string, RequestInit])[1].body as string);
    expect(body2.changed.map((p: ComposerPage) => p.id)).toEqual(['p3']);
  });
});
