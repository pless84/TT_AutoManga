import type { StateCreator } from 'zustand';
import type { ComposerElement, ImageSlotElement, PageImageElement, QuadCorners, CornerPoint } from '../../types';
import { DEFAULT_CORNERS } from '../../types';
import { uid } from './templates';
import type { ComposerStore } from './types';

type ElementsSlice = Pick<ComposerStore,
  'addElement' | 'updateElement' | 'removeElement' | 'convertSlotToImage' | 'addFrame'
  | 'splitFrame' | 'createSplitPair' | 'addPageImage' | 'autoGap' | 'setAllFrameBorders'
  | 'snapFramesToEdge'>;

/** Element edits on the current page and the frame layout tools (split, gap, borders, snap). */
export const createElementsSlice: StateCreator<ComposerStore, [], [], ElementsSlice> = (set, get) => ({
  addElement: (element) => {
    get().commit();
    set(state => {
      const pageIdx = state.pages.findIndex(p => p.id === state.currentPageId);
      if (pageIdx === -1) return state;
      const pages = [...state.pages];
      pages[pageIdx] = {
        ...pages[pageIdx],
        elements: [...pages[pageIdx].elements, element],
      };
      return { pages, selectedElementId: element.id };
    });
  },

  updateElement: (elementId, updates) => {
    set(state => {
      const pageIdx = state.pages.findIndex(p => p.id === state.currentPageId);
      if (pageIdx === -1) return state;
      const pages = [...state.pages];
      pages[pageIdx] = {
        ...pages[pageIdx],
        elements: pages[pageIdx].elements.map(el =>
          el.id === elementId ? { ...el, ...updates } : el
        ) as ComposerElement[],
      };
      return { pages };
    });
  },

  removeElement: (elementId) => {
    get().commit();
    set(state => {
      const pageIdx = state.pages.findIndex(p => p.id === state.currentPageId);
      if (pageIdx === -1) return state;
      const pages = [...state.pages];
      pages[pageIdx] = {
        ...pages[pageIdx],
        elements: pages[pageIdx].elements.filter(el => el.id !== elementId),
      };
      return { pages, selectedElementId: state.selectedElementId === elementId ? null : state.selectedElementId };
    });
  },

  convertSlotToImage: (elementId, src) => {
    get().commit();
    set(state => {
      const pageIdx = state.pages.findIndex(p => p.id === state.currentPageId);
      if (pageIdx === -1) return state;
      const pages = [...state.pages];
      const el = pages[pageIdx].elements.find(e => e.id === elementId);
      if (!el) return state;
      if (el.type === 'image-slot') {
        const { label, ...base } = el;
        const imageEl = { ...base, type: 'image' as const, src };
        pages[pageIdx] = {
          ...pages[pageIdx],
          elements: pages[pageIdx].elements.map(e => e.id === elementId ? imageEl : e),
        };
      } else if (el.type === 'image') {
        // Replace image on an already-converted element
        pages[pageIdx] = {
          ...pages[pageIdx],
          elements: pages[pageIdx].elements.map(e => e.id === elementId ? { ...e, src } : e),
        };
      } else {
        return state;
      }
      return { pages };
    });
  },

  addFrame: () => {
    const page = get().pages.find(p => p.id === get().currentPageId);
    if (!page) return;
    get().commit();
    const newEl: ImageSlotElement = {
      id: uid(),
      type: 'image-slot',
      x: 35,
      y: 35,
      width: 30,
      height: 30,
      rotation: 0,
      zIndex: page.elements.length,
      locked: false,
      visible: true,
      label: `Frame ${page.elements.length + 1}`,
    };
    set(state => {
      const pageIdx = state.pages.findIndex(p => p.id === state.currentPageId);
      if (pageIdx === -1) return state;
      const pages = [...state.pages];
      pages[pageIdx] = {
        ...pages[pageIdx],
        elements: [...pages[pageIdx].elements, newEl],
      };
      return { pages, selectedElementId: newEl.id };
    });
  },

  splitFrame: (elementId, axis, cutPct, gutterPct = 2) => {
    const page = get().pages.find(p => p.id === get().currentPageId);
    const el = page?.elements.find(e => e.id === elementId);
    // only plain rectangles split cleanly — corner-deformed frames keep their shape
    if (!page || !el || el.type !== 'image-slot' || el.corners) return null;
    const g = gutterPct / 2;
    const minSize = 5;
    const make = (rect: { x: number; y: number; width: number; height: number }, suffix: string): ImageSlotElement => ({
      id: uid(),
      type: 'image-slot',
      x: Math.round(rect.x * 100) / 100,
      y: Math.round(rect.y * 100) / 100,
      width: Math.round(rect.width * 100) / 100,
      height: Math.round(rect.height * 100) / 100,
      rotation: 0,
      zIndex: el.zIndex,
      locked: false,
      visible: true,
      label: `${el.label || 'Frame'}${suffix}`,
    });
    let pair: [{ x: number; y: number; width: number; height: number },
               { x: number; y: number; width: number; height: number }];
    if (axis === 'x') {
      if (cutPct <= el.x + minSize + g || cutPct >= el.x + el.width - minSize - g) return null;
      pair = [
        { x: el.x, y: el.y, width: cutPct - g - el.x, height: el.height },
        { x: cutPct + g, y: el.y, width: el.x + el.width - (cutPct + g), height: el.height },
      ];
    } else {
      if (cutPct <= el.y + minSize + g || cutPct >= el.y + el.height - minSize - g) return null;
      pair = [
        { x: el.x, y: el.y, width: el.width, height: cutPct - g - el.y },
        { x: el.x, y: cutPct + g, width: el.width, height: el.y + el.height - (cutPct + g) },
      ];
    }
    const [a, b] = [make(pair[0], 'a'), make(pair[1], 'b')];
    get().commit();
    set(state => {
      const pageIdx = state.pages.findIndex(p => p.id === state.currentPageId);
      if (pageIdx === -1) return state;
      const pages = [...state.pages];
      pages[pageIdx] = {
        ...pages[pageIdx],
        elements: pages[pageIdx].elements.flatMap(e =>
          e.id === elementId ? [a, b] : [e]),
      };
      return { pages, selectedElementId: b.id };
    });
    return [a.id, b.id];
  },

  createSplitPair: (axis, cutPct, gutterPct = 2, marginPct = 2) => {
    const page = get().pages.find(p => p.id === get().currentPageId);
    if (!page) return null;
    const g = gutterPct / 2;
    const lo = marginPct, hi = 100 - marginPct;
    if (cutPct <= lo + 5 || cutPct >= hi - 5) return null;
    get().commit();
    const mk = (rect: { x: number; y: number; width: number; height: number }, label: string): ImageSlotElement => ({
      id: uid(), type: 'image-slot', rotation: 0, locked: false, visible: true,
      zIndex: page.elements.length,
      x: Math.round(rect.x * 100) / 100, y: Math.round(rect.y * 100) / 100,
      width: Math.round(rect.width * 100) / 100, height: Math.round(rect.height * 100) / 100,
      label,
    });
    const pair = axis === 'x'
      ? [mk({ x: lo, y: lo, width: cutPct - g - lo, height: hi - lo }, 'Frame 1'),
         mk({ x: cutPct + g, y: lo, width: hi - (cutPct + g), height: hi - lo }, 'Frame 2')]
      : [mk({ x: lo, y: lo, width: hi - lo, height: cutPct - g - lo }, 'Frame 1'),
         mk({ x: lo, y: cutPct + g, width: hi - lo, height: hi - (cutPct + g) }, 'Frame 2')];
    set(state => {
      const pageIdx = state.pages.findIndex(p => p.id === state.currentPageId);
      if (pageIdx === -1) return state;
      const pages = [...state.pages];
      pages[pageIdx] = {
        ...pages[pageIdx],
        elements: [...pages[pageIdx].elements, ...pair],
      };
      return { pages, selectedElementId: pair[1].id };
    });
    return [pair[0].id, pair[1].id];
  },

  addPageImage: () => {
    const page = get().pages.find(p => p.id === get().currentPageId);
    if (!page) return;
    get().commit();
    const newEl: PageImageElement = {
      id: uid(),
      type: 'page-image',
      x: 35,
      y: 35,
      width: 30,
      height: 30,
      rotation: 0,
      zIndex: page.elements.length,
      locked: false,
      visible: true,
      src: '',
    };
    set(state => {
      const pageIdx = state.pages.findIndex(p => p.id === state.currentPageId);
      if (pageIdx === -1) return state;
      const pages = [...state.pages];
      pages[pageIdx] = {
        ...pages[pageIdx],
        elements: [...pages[pageIdx].elements, newEl],
      };
      return { pages, selectedElementId: newEl.id };
    });
  },

  autoGap: (gapPercent) => {
    const page = get().pages.find(p => p.id === get().currentPageId);
    console.log('[autoGap] called gapPercent=', gapPercent, 'page=', page?.id, 'elements=', page?.elements.length);
    if (!page) return;

    // Working copy: each frame carries its bbox (canvas %) and a mutable
    // deep copy of its corners (bbox %).  Frames without corners get the
    // default rectangle so the algorithm can treat everything uniformly.
    type Frame = {
      id: string;
      x: number; y: number; w: number; h: number;
      corners: QuadCorners;
      hadCorners: boolean; // whether the original element explicitly set corners
    };
    const frames: Frame[] = page.elements
      // page-image is intentionally excluded — it's a free-floating breakout
      // element and shouldn't be auto-aligned to the panel grid.
      .filter(el => el.type === 'image-slot' || el.type === 'image')
      .map(el => {
        const c = el.corners ?? DEFAULT_CORNERS;
        return {
          id: el.id,
          x: el.x, y: el.y, w: el.width, h: el.height,
          corners: {
            tl: { x: c.tl.x, y: c.tl.y },
            tr: { x: c.tr.x, y: c.tr.y },
            br: { x: c.br.x, y: c.br.y },
            bl: { x: c.bl.x, y: c.bl.y },
          },
          hadCorners: !!el.corners,
        };
      });
    if (frames.length < 2) {
      console.log('[autoGap] only', frames.length, 'frame(s) — nothing to gap');
      return;
    }

    console.log('[autoGap] processing', frames.length, 'frames, gap=', gapPercent + '%');
    const TOL = 0.5; // canvas-% tolerance for "touching"
    const modified = new Set<string>();

    // --- geometry helpers (all canvas-% space) ---
    const canvasPos = (f: Frame, c: CornerPoint): CornerPoint => ({
      x: f.x + (c.x / 100) * f.w,
      y: f.y + (c.y / 100) * f.h,
    });
    const toBboxPct = (f: Frame, pt: CornerPoint): CornerPoint => ({
      x: f.w > 0 ? ((pt.x - f.x) / f.w) * 100 : 0,
      y: f.h > 0 ? ((pt.y - f.y) / f.h) * 100 : 0,
    });
    const clampCorner = (v: number) => Math.max(-100, Math.min(200, v));
    const norm2 = (vx: number, vy: number): [number, number] => {
      const m = Math.hypot(vx, vy);
      return m > 1e-9 ? [vx / m, vy / m] : [0, 1];
    };

    /**
     * Parallelize two touching edges to their average direction and insert
     * a gap.  Each edge keeps its own midpoint (shifted perpendicular by
     * half the gap) and its own length.
     *
     * @param aTop/aBot   endpoints of A's touching edge (canvas %)
     * @param bTop/bBot   endpoints of B's touching edge (canvas %)
     * @param perpAx/perpAy  unit perpendicular pointing AWAY from B (for A)
     * @param perpBx/perpBy  unit perpendicular pointing AWAY from A (for B)
     * @param setA  callback to write A's new endpoints back as bbox-% corners
     * @param setB  callback to write B's new endpoints back as bbox-% corners
     */
    const parallelize = (
      aTop: CornerPoint, aBot: CornerPoint,
      bTop: CornerPoint, bBot: CornerPoint,
      perpAx: number, perpAy: number,
      perpBx: number, perpBy: number,
      half: number,
      setA: (topPct: CornerPoint, botPct: CornerPoint) => void,
      setB: (topPct: CornerPoint, botPct: CornerPoint) => void,
    ) => {
      const [dAx, dAy] = norm2(aBot.x - aTop.x, aBot.y - aTop.y);
      const [dBx, dBy] = norm2(bBot.x - bTop.x, bBot.y - bTop.y);
      // Average direction (bisector of the two edge directions)
      const [avgX, avgY] = norm2(dAx + dBx, dAy + dBy);
      const lenA = Math.hypot(aBot.x - aTop.x, aBot.y - aTop.y);
      const lenB = Math.hypot(bBot.x - bTop.x, bBot.y - bTop.y);
      const midAx = (aTop.x + aBot.x) / 2, midAy = (aTop.y + aBot.y) / 2;
      const midBx = (bTop.x + bBot.x) / 2, midBy = (bTop.y + bBot.y) / 2;
      // Shift midpoints perpendicular by half-gap
      const nMidAx = midAx + perpAx * half, nMidAy = midAy + perpAy * half;
      const nMidBx = midBx + perpBx * half, nMidBy = midBy + perpBy * half;
      setA(
        { x: nMidAx - avgX * lenA / 2, y: nMidAy - avgY * lenA / 2 },
        { x: nMidAx + avgX * lenA / 2, y: nMidAy + avgY * lenA / 2 },
      );
      setB(
        { x: nMidBx - avgX * lenB / 2, y: nMidBy - avgY * lenB / 2 },
        { x: nMidBx + avgX * lenB / 2, y: nMidBy + avgY * lenB / 2 },
      );
    };

    /** Horizontal touch: A's right edge meets B's left edge. */
    const doH = (A: Frame, B: Frame) => {
      const aTop = canvasPos(A, A.corners.tr), aBot = canvasPos(A, A.corners.br);
      const bTop = canvasPos(B, B.corners.tl), bBot = canvasPos(B, B.corners.bl);
      // Current visible spacing between A's right edge and B's left edge
      const aRightX = (aTop.x + aBot.x) / 2;
      const bLeftX = (bTop.x + bBot.x) / 2;
      const currentSpacing = bLeftX - aRightX;
      // Adjust to reach exactly gapPercent (positive = push apart, negative = pull together)
      const half = (gapPercent - currentSpacing) / 2;
      if (Math.abs(half) <= 0.001) return;
      parallelize(
        aTop, aBot, bTop, bBot,
        -1, 0,  // A shifts left
        1, 0,   // B shifts right
        half,
        (tp, bp) => {
          A.corners.tr = { x: clampCorner(toBboxPct(A, tp).x), y: clampCorner(toBboxPct(A, tp).y) };
          A.corners.br = { x: clampCorner(toBboxPct(A, bp).x), y: clampCorner(toBboxPct(A, bp).y) };
        },
        (tp, bp) => {
          B.corners.tl = { x: clampCorner(toBboxPct(B, tp).x), y: clampCorner(toBboxPct(B, tp).y) };
          B.corners.bl = { x: clampCorner(toBboxPct(B, bp).x), y: clampCorner(toBboxPct(B, bp).y) };
        },
      );
    };
    /** Vertical touch: A's bottom edge meets B's top edge. */
    const doV = (A: Frame, B: Frame) => {
      const aL = canvasPos(A, A.corners.bl), aR = canvasPos(A, A.corners.br);
      const bL = canvasPos(B, B.corners.tl), bR = canvasPos(B, B.corners.tr);
      // Current visible spacing between A's bottom edge and B's top edge
      const aBottomY = (aL.y + aR.y) / 2;
      const bTopY = (bL.y + bR.y) / 2;
      const currentSpacing = bTopY - aBottomY;
      // Adjust to reach exactly gapPercent (positive = push apart, negative = pull together)
      const half = (gapPercent - currentSpacing) / 2;
      if (Math.abs(half) <= 0.001) return;
      parallelize(
        aL, aR, bL, bR,
        0, -1,  // A shifts up
        0, 1,   // B shifts down
        half,
        (lp, rp) => {
          A.corners.bl = { x: clampCorner(toBboxPct(A, lp).x), y: clampCorner(toBboxPct(A, lp).y) };
          A.corners.br = { x: clampCorner(toBboxPct(A, rp).x), y: clampCorner(toBboxPct(A, rp).y) };
        },
        (lp, rp) => {
          B.corners.tl = { x: clampCorner(toBboxPct(B, lp).x), y: clampCorner(toBboxPct(B, lp).y) };
          B.corners.tr = { x: clampCorner(toBboxPct(B, rp).x), y: clampCorner(toBboxPct(B, rp).y) };
        },
      );
    };

    // Touch detection (bbox based).
    // "Touching" means: B sits beside A (no overlap) AND the spacing between
    // them is within the current gapPercent. This means:
    //   - manga templates (spacing=0) match when gapPercent>=0
    //   - photo-grid templates (spacing=2) match when gapPercent>=2
    //   - raising gapPercent on photo-grid still expands the gap
    const hTouch = (A: Frame, B: Frame) => {
      const gap = B.x - (A.x + A.w);
      return gap >= -TOL && gap <= gapPercent &&
        (A.y + A.h) > B.y && (B.y + B.h) > A.y;
    };
    const vTouch = (A: Frame, B: Frame) => {
      const gap = B.y - (A.y + A.h);
      return gap >= -TOL && gap <= gapPercent &&
        (A.x + A.w) > B.x && (B.x + B.w) > A.x;
    };

    for (let i = 0; i < frames.length; i++) {
      for (let j = i + 1; j < frames.length; j++) {
        const A = frames[i], B = frames[j];
        if (hTouch(A, B)) { doH(A, B); modified.add(A.id); modified.add(B.id); }
        if (hTouch(B, A)) { doH(B, A); modified.add(A.id); modified.add(B.id); }
        if (vTouch(A, B)) { doV(A, B); modified.add(A.id); modified.add(B.id); }
        if (vTouch(B, A)) { doV(B, A); modified.add(A.id); modified.add(B.id); }
      }
    }

    if (modified.size === 0) {
      console.log('[autoGap] no touching frames detected');
      return;
    }
    console.log('[autoGap] modifying', modified.size, 'frames');
    get().commit();
    set(state => {
      const pageIdx = state.pages.findIndex(p => p.id === state.currentPageId);
      if (pageIdx === -1) return state;
      const pages = [...state.pages];
      pages[pageIdx] = {
        ...pages[pageIdx],
        elements: pages[pageIdx].elements.map(el => {
          if (!modified.has(el.id)) return el;
          const f = frames.find(fr => fr.id === el.id);
          if (!f) return el;
          return {
            ...el,
            corners: {
              tl: { x: f.corners.tl.x, y: f.corners.tl.y },
              tr: { x: f.corners.tr.x, y: f.corners.tr.y },
              br: { x: f.corners.br.x, y: f.corners.br.y },
              bl: { x: f.corners.bl.x, y: f.corners.bl.y },
            },
          } as ComposerElement;
        }),
      };
      console.log('[autoGap] wrote updated corners to', modified.size, 'elements');
      return { pages };
    });
  },

  setAllFrameBorders: (width) => {
    // slider-driven: one undo step per drag
    get().commit('allFrameBorders');
    set(state => {
      const pageIdx = state.pages.findIndex(p => p.id === state.currentPageId);
      if (pageIdx === -1) return state;
      const pages = [...state.pages];
      pages[pageIdx] = {
        ...pages[pageIdx],
        elements: pages[pageIdx].elements.map(el => {
          if (el.type === 'image-slot' || el.type === 'image') {
            return { ...el, frameBorderWidth: width };
          }
          return el;
        }) as ComposerElement[],
      };
      return { pages };
    });
  },

  /** Snap frame edges near the page boundary to be parallel with a uniform margin. */
  snapFramesToEdge: (margin = 2) => {
    get().commit();
    set(state => {
      const pageIdx = state.pages.findIndex(p => p.id === state.currentPageId);
      if (pageIdx === -1) return state;
      const pages = [...state.pages];
      const page = { ...pages[pageIdx] };
      const THRESHOLD = margin + 2; // % from page edge — anything closer gets snapped

      const toPageX = (el: ComposerElement, cx: number) => el.x + cx * el.width / 100;
      const toPageY = (el: ComposerElement, cy: number) => el.y + cy * el.height / 100;
      const fromPageX = (el: ComposerElement, px: number) => (px - el.x) * 100 / el.width;
      const fromPageY = (el: ComposerElement, py: number) => (py - el.y) * 100 / el.height;

      page.elements = page.elements.map(el => {
        if (el.type !== 'image-slot' && el.type !== 'image' && el.type !== 'page-image') return el;
        const c = el.corners;
        const corners = c ? {
          tl: { x: c.tl.x, y: c.tl.y },
          tr: { x: c.tr.x, y: c.tr.y },
          br: { x: c.br.x, y: c.br.y },
          bl: { x: c.bl.x, y: c.bl.y },
        } : {
          tl: { x: 0, y: 0 },
          tr: { x: 100, y: 0 },
          br: { x: 100, y: 100 },
          bl: { x: 0, y: 100 },
        };
        let changed = false;

        // Left edge (BL → TL): snap to vertical at page-x = margin
        if (toPageX(el, corners.bl.x) < THRESHOLD && toPageX(el, corners.tl.x) < THRESHOLD) {
          const sx = fromPageX(el, margin);
          corners.bl.x = sx; corners.tl.x = sx;
          changed = true;
        }
        // Right edge (TR → BR): snap to vertical at page-x = 100 - margin
        if (toPageX(el, corners.tr.x) > 100 - THRESHOLD && toPageX(el, corners.br.x) > 100 - THRESHOLD) {
          const sx = fromPageX(el, 100 - margin);
          corners.tr.x = sx; corners.br.x = sx;
          changed = true;
        }
        // Top edge (TL → TR): snap to horizontal at page-y = margin
        if (toPageY(el, corners.tl.y) < THRESHOLD && toPageY(el, corners.tr.y) < THRESHOLD) {
          const sy = fromPageY(el, margin);
          corners.tl.y = sy; corners.tr.y = sy;
          changed = true;
        }
        // Bottom edge (BR → BL): snap to horizontal at page-y = 100 - margin
        if (toPageY(el, corners.br.y) > 100 - THRESHOLD && toPageY(el, corners.bl.y) > 100 - THRESHOLD) {
          const sy = fromPageY(el, 100 - margin);
          corners.br.y = sy; corners.bl.y = sy;
          changed = true;
        }

        if (changed) return { ...el, corners };
        return el;
      }) as ComposerElement[];

      pages[pageIdx] = page;
      return { pages };
    });
  },
});
