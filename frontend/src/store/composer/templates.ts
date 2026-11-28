import type { ComposerPage, ComposerElement, ComposerTemplate } from '../../types';

export const r2 = (n: number) => Math.round(n * 100) / 100;

/**
 * Generate image-slot elements from a row specification.
 * Each number in `rows` is the column count for that row.
 * All rows share equal height. Margin/gap are in canvas-%.
 *
 * Example: genRows([2, 3]) → row 1 has 2 equal cols, row 2 has 3 equal cols.
 */
function genRows(
  rows: number[],
  opts: { margin?: number; gap?: number; labelStart?: number } = {},
) {
  const margin = opts.margin ?? 2;
  const gap = opts.gap ?? 2;
  const labelStart = opts.labelStart ?? 1;
  const nRows = rows.length;
  const rowH = (100 - 2 * margin - (nRows - 1) * gap) / nRows;

  const elements: {
    type: 'image-slot';
    x: number; y: number; width: number; height: number;
    rotation: number; label: string;
  }[] = [];

  let idx = labelStart;
  let y = margin;

  for (const cols of rows) {
    const colW = (100 - 2 * margin - (cols - 1) * gap) / cols;
    let x = margin;
    for (let c = 0; c < cols; c++) {
      elements.push({
        type: 'image-slot',
        x: r2(x), y: r2(y),
        width: r2(colW), height: r2(rowH),
        rotation: 0,
        label: String(idx),
      });
      x += colW + gap;
      idx++;
    }
    y += rowH + gap;
  }
  return elements;
}

const M = 2; // default margin %
const G = 2; // default gap %

const TEMPLATES: ComposerTemplate[] = [
  {
    id: 'blank',
    name: 'Blank',
    nameZh: '空白页',
    width: 600,
    height: 900,
    elements: [],
  },
  // --- Manga layouts (margin=2, gap=2) ---
  {
    id: 'manga-2v',
    name: 'Manga 2V',
    nameZh: '漫画 2竖',
    width: 600, height: 900,
    elements: genRows([1, 1], { margin: M, gap: G }),
  },
  {
    id: 'manga-2h',
    name: 'Manga 2H',
    nameZh: '漫画 2横',
    width: 600, height: 900,
    elements: genRows([2], { margin: M, gap: G }),
  },
  {
    id: 'manga-3',
    name: 'Manga 3',
    nameZh: '漫画 3格',
    width: 600, height: 900,
    elements: genRows([1, 2], { margin: M, gap: G }),
  },
  {
    id: 'manga-4',
    name: 'Manga 4',
    nameZh: '漫画 4格',
    width: 600, height: 900,
    elements: genRows([2, 2], { margin: M, gap: G }),
  },
  {
    id: 'manga-6',
    name: 'Manga 6',
    nameZh: '漫画 6格',
    width: 600, height: 900,
    elements: genRows([2, 2, 2], { margin: M, gap: G }),
  },
  {
    id: 'manga-8',
    name: 'Manga 8',
    nameZh: '漫画 8格',
    width: 600, height: 900,
    elements: genRows([4, 4], { margin: M, gap: G }),
  },
  // --- Flexible column layouts (margin=2, gap=2) ---
  {
    id: 'grid-12',
    name: 'Grid 1+2',
    nameZh: '1+2 布局',
    width: 600, height: 900,
    elements: genRows([1, 2], { margin: M, gap: G }),
  },
  {
    id: 'grid-21',
    name: 'Grid 2+1',
    nameZh: '2+1 布局',
    width: 600, height: 900,
    elements: genRows([2, 1], { margin: M, gap: G }),
  },
  {
    id: 'grid-23',
    name: 'Grid 2+3',
    nameZh: '2+3 布局',
    width: 600, height: 900,
    elements: genRows([2, 3], { margin: M, gap: G }),
  },
  {
    id: 'grid-32',
    name: 'Grid 3+2',
    nameZh: '3+2 布局',
    width: 600, height: 900,
    elements: genRows([3, 2], { margin: M, gap: G }),
  },
  {
    id: 'grid-232',
    name: 'Grid 2+3+2',
    nameZh: '2+3+2 布局',
    width: 600, height: 900,
    elements: genRows([2, 3, 2], { margin: M, gap: G }),
  },
  {
    id: 'grid-323',
    name: 'Grid 3+2+3',
    nameZh: '3+2+3 布局',
    width: 600, height: 900,
    elements: genRows([3, 2, 3], { margin: M, gap: G }),
  },
  {
    id: 'grid-223',
    name: 'Grid 2+2+3',
    nameZh: '2+2+3 布局',
    width: 600, height: 900,
    elements: genRows([2, 2, 3], { margin: M, gap: G }),
  },
  // --- Hero / emphasis layouts (large frame in bottom-right) ---
  {
    id: 'hero-br-4',
    name: 'Hero BR',
    nameZh: '强调·右下大',
    width: 600, height: 900,
    elements: [
      { type: 'image-slot', x: 2, y: 2,    width: 30, height: 47, rotation: 0, label: '1' },
      { type: 'image-slot', x: 34, y: 2,   width: 30, height: 47, rotation: 0, label: '2' },
      { type: 'image-slot', x: 2, y: 51,   width: 30, height: 47, rotation: 0, label: '3' },
      { type: 'image-slot', x: 34, y: 51,  width: 64, height: 47, rotation: 0, label: '4' },
    ],
  },
  {
    id: 'hero-br-wide',
    name: 'Hero BR Wide',
    nameZh: '强调·右下宽',
    width: 600, height: 900,
    elements: [
      { type: 'image-slot', x: 2, y: 2,    width: 96, height: 30, rotation: 0, label: '1' },
      { type: 'image-slot', x: 2, y: 34,   width: 30, height: 64, rotation: 0, label: '2' },
      { type: 'image-slot', x: 34, y: 34,  width: 64, height: 64, rotation: 0, label: '3' },
    ],
  },
  {
    id: 'hero-splash',
    name: 'Hero Splash',
    nameZh: '强调·大特写',
    width: 600, height: 900,
    elements: [
      { type: 'image-slot', x: 2, y: 2,    width: 30, height: 30, rotation: 0, label: '1' },
      { type: 'image-slot', x: 34, y: 2,   width: 30, height: 30, rotation: 0, label: '2' },
      { type: 'image-slot', x: 66, y: 2,   width: 32, height: 30, rotation: 0, label: '3' },
      { type: 'image-slot', x: 2, y: 34,   width: 30, height: 64, rotation: 0, label: '4' },
      { type: 'image-slot', x: 34, y: 34,  width: 64, height: 64, rotation: 0, label: '5' },
    ],
  },
  // --- Photo layouts (keep existing, already have built-in margins) ---
  {
    id: 'photo-full',
    name: 'Photo Full',
    nameZh: '写真全幅',
    width: 600, height: 900,
    elements: genRows([1], { margin: M, gap: G }),
  },
  {
    id: 'photo-grid-4',
    name: 'Photo Grid 4',
    nameZh: '写真 4格',
    width: 600, height: 900,
    elements: genRows([2, 2], { margin: M, gap: G }),
  },
  {
    id: 'photo-grid-9',
    name: 'Photo Grid 9',
    nameZh: '写真 9格',
    width: 600, height: 900,
    elements: genRows([3, 3, 3], { margin: M, gap: G }),
  },
];

let idCounter = 0;
export const uid = () => `el_${Date.now()}_${++idCounter}`;
export const pageUid = () => `page_${Date.now()}_${++idCounter}`;

export function templateToElements(template: ComposerTemplate): ComposerElement[] {
  return template.elements.map((el: Partial<ComposerElement>, i: number) => ({
    ...el,
    id: uid(),
    zIndex: i,
    locked: false,
    visible: true,
  })) as ComposerElement[];
}

export function makePage(templateId: string, order: number): ComposerPage {
  const template = TEMPLATES.find(t => t.id === templateId) || TEMPLATES[0];
  return {
    id: pageUid(),
    name: `Page ${order + 1}`,
    templateId,
    width: template.width,
    height: template.height,
    elements: templateToElements(template),
    order,
  };
}

export { TEMPLATES };
