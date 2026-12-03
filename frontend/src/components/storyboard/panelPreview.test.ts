import { describe, expect, it } from 'vitest';
import type { ComposerElement, ComposerPage } from '../../types';
import { defaultPreviewPanel, dialogueUpdates, findPanelOnPages, normalizeImageUrl } from './panelPreview';

const base = { x: 0, y: 0, width: 50, height: 50, rotation: 0, zIndex: 1, locked: false, visible: true };

function img(id: string, src: string, originalSrc?: string): ComposerElement {
  return { ...base, id, type: 'image', src, ...(originalSrc ? { originalSrc } : {}) };
}

function page(id: string, order: number, elements: ComposerElement[]): ComposerPage {
  return { id, name: id, templateId: 'manga-4', width: 600, height: 900, order, elements };
}

const A = '/api/assets/file/aaa';
const B = '/api/assets/file/bbb';

describe('findPanelOnPages', () => {
  it('matches by src', () => {
    const pages = [page('p1', 0, [img('e1', B)]), page('p2', 1, [img('e2', A)])];
    const hit = findPanelOnPages({ image: A }, pages);
    expect(hit?.page.id).toBe('p2');
    expect(hit?.index).toBe(1);
    expect(hit?.element.id).toBe('e2');
  });

  it('matches by originalSrc', () => {
    const pages = [page('p1', 0, [img('e1', 'data:image/png;base64,xx', A)])];
    expect(findPanelOnPages({ image: A }, pages)?.element.id).toBe('e1');
  });

  it('matches page-image elements', () => {
    const el: ComposerElement = { ...base, id: 'f1', type: 'page-image', src: A };
    expect(findPanelOnPages({ image: A }, [page('p1', 0, [el])])?.element.id).toBe('f1');
  });

  it('returns null when the panel has no image', () => {
    expect(findPanelOnPages({ image: undefined }, [page('p1', 0, [img('e1', A)])])).toBeNull();
    expect(findPanelOnPages({ image: '' }, [page('p1', 0, [img('e1', A)])])).toBeNull();
  });

  it('returns null when no page shows it', () => {
    expect(findPanelOnPages({ image: A }, [page('p1', 0, [img('e1', B)])])).toBeNull();
    expect(findPanelOnPages({ image: A }, [])).toBeNull();
    expect(findPanelOnPages({ image: A }, undefined)).toBeNull();
  });

  it('takes the page with the lowest order when several match', () => {
    const pages = [page('late', 5, [img('e1', A)]), page('other', 0, [img('e0', B)]), page('early', 2, [img('e2', A)])];
    const hit = findPanelOnPages({ image: A }, pages);
    expect(hit?.page.id).toBe('early');
    expect(hit?.index).toBe(1);
  });

  it('ignores a ?w= thumbnail query and the origin', () => {
    expect(findPanelOnPages({ image: `${A}?w=512` }, [page('p1', 0, [img('e1', A)])])?.page.id).toBe('p1');
    expect(findPanelOnPages({ image: A }, [page('p1', 0, [img('e1', `http://localhost:5180${A}?w=256`)])])?.page.id).toBe('p1');
  });

  it('ignores non-image elements', () => {
    const slot: ComposerElement = { ...base, id: 's1', type: 'image-slot', label: A };
    expect(findPanelOnPages({ image: A }, [page('p1', 0, [slot])])).toBeNull();
  });
});

describe('normalizeImageUrl', () => {
  it('keeps other query parameters', () => {
    expect(normalizeImageUrl(`${A}?w=128&v=3`)).toBe(`${A}?v=3`);
  });
  it('leaves data URLs alone', () => {
    expect(normalizeImageUrl('data:image/png;base64,a?w=1')).toBe('data:image/png;base64,a?w=1');
  });
});

describe('defaultPreviewPanel', () => {
  it('picks the first panel with an image, else the first', () => {
    expect(defaultPreviewPanel([{ image: undefined }, { image: A }])?.image).toBe(A);
    const none = [{ image: undefined }, { image: undefined }];
    expect(defaultPreviewPanel(none)).toBe(none[0]);
    expect(defaultPreviewPanel([])).toBeUndefined();
  });
});

describe('dialogueUpdates', () => {
  const pg = page('p1', 0, [img('e1', `http://host${A}?w=256`)]);

  it('sends changed dialogue and characters of panels on the page', () => {
    const local = [
      { id: 'a', image: A, dialogue: 'new', characters: ['Ann', 'Bob'] },
      { id: 'b', image: B, dialogue: 'elsewhere', characters: [] },
    ];
    const server = [
      { id: 'a', dialogue: 'old', characters: ['Ann'] },
      { id: 'b', dialogue: 'other', characters: [] },
    ];
    expect(dialogueUpdates(pg, local, server)).toEqual([
      { id: 'a', updates: { dialogue: 'new', characters: ['Ann', 'Bob'] } },
    ]);
  });

  it('skips unchanged panels and panels the server lacks', () => {
    const local = [
      { id: 'a', image: A, dialogue: 'same', characters: ['Ann'] },
      { id: 'x', image: A, dialogue: 'new', characters: [] },
    ];
    expect(dialogueUpdates(pg, local, [{ id: 'a', dialogue: 'same', characters: ['Ann'] }])).toEqual([]);
  });
});
