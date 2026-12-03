import type { ComposerElement, ComposerPage, Panel } from '../../types';

export interface PanelOnPage {
  page: ComposerPage;
  /** 0-based position of `page` among the pages sorted by `order`. */
  index: number;
  /** The image / page-image element showing the panel's picture. */
  element: ComposerElement;
}

/** An image URL reduced for comparison: no origin, no `w=` thumbnail query.
    Data URLs and blobs are compared as they are. */
export function normalizeImageUrl(url: string): string {
  if (/^(data|blob):/i.test(url)) return url;
  const noOrigin = url.replace(/^https?:\/\/[^/]+/i, '');
  const q = noOrigin.indexOf('?');
  if (q < 0) return noOrigin;
  const params = new URLSearchParams(noOrigin.slice(q + 1));
  params.delete('w');
  const rest = params.toString();
  return noOrigin.slice(0, q) + (rest ? `?${rest}` : '');
}

function elementSources(el: ComposerElement): string[] {
  if (el.type === 'image') return [el.src, el.originalSrc].filter((s): s is string => !!s);
  if (el.type === 'page-image') return el.src ? [el.src] : [];
  return [];
}

/** The first page (by `order`) with an image or page-image element whose
    `src` (or `originalSrc`) is the panel's picture; null when the panel has
    no picture or no page shows it. */
export function findPanelOnPages(
  panel: Pick<Panel, 'image'>,
  pages: ComposerPage[] | null | undefined,
): PanelOnPage | null {
  if (!panel.image || !pages?.length) return null;
  const target = normalizeImageUrl(panel.image);
  const sorted = pages
    .map((page, i) => ({ page, i }))
    .sort((a, b) => (a.page.order ?? a.i) - (b.page.order ?? b.i) || a.i - b.i)
    .map(({ page }) => page);
  for (let index = 0; index < sorted.length; index++) {
    const page = sorted[index];
    const element = (page.elements || []).find(el =>
      elementSources(el).some(src => normalizeImageUrl(src) === target));
    if (element) return { page, index, element };
  }
  return null;
}

/** The panel the preview starts on: the first one with a picture, else the first. */
export function defaultPreviewPanel<T extends Pick<Panel, 'image'>>(panels: T[]): T | undefined {
  return panels.find(p => !!p.image) ?? panels[0];
}

/** The lettering fields of panels shown on `page` that the Storyboard
    changed and the server doesn't have yet: one PATCH body per panel id.
    Only panels the server knows (same id) are included. */
export function dialogueUpdates(
  page: Pick<ComposerPage, 'elements'>,
  local: Pick<Panel, 'id' | 'image' | 'dialogue' | 'characters'>[],
  server: Pick<Panel, 'id' | 'dialogue' | 'characters'>[],
): { id: string; updates: Partial<Pick<Panel, 'dialogue' | 'characters'>> }[] {
  const shown = new Set((page.elements || []).flatMap(elementSources).map(normalizeImageUrl));
  const stored = new Map(server.map(p => [p.id, p]));
  const out: { id: string; updates: Partial<Pick<Panel, 'dialogue' | 'characters'>> }[] = [];
  for (const panel of local) {
    const known = stored.get(panel.id);
    if (!known || !panel.image || !shown.has(normalizeImageUrl(panel.image))) continue;
    const updates: Partial<Pick<Panel, 'dialogue' | 'characters'>> = {};
    if ((panel.dialogue ?? '') !== (known.dialogue ?? '')) updates.dialogue = panel.dialogue ?? '';
    if (Array.isArray(panel.characters)
      && JSON.stringify(panel.characters) !== JSON.stringify(known.characters ?? [])) {
      updates.characters = panel.characters;
    }
    if (Object.keys(updates).length) out.push({ id: panel.id, updates });
  }
  return out;
}
