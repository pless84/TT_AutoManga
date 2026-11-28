import type { ImageElement } from '../../types';

/** [x, y, w, h] */
export type Rect = [number, number, number, number];

/** Where an image element's picture comes from and where it goes, as the server renderer
    (backend/render/renderer.py image_rects) computes it; both are checked against
    backend/tests/fixtures/image_crop_cases.json.
    - source, in image pixels: object-fit cover, or the element's cropArea (fractions of the image);
    - dest, in pixels of the element's own ew x eh box: imageScale about the centre (0/unset = 1),
      imageOffsetX/Y in percent of the box (Canvas.tsx's translate(%) scale() on the <img>). */
export function imageRects(
  el: Pick<ImageElement, 'cropArea' | 'imageScale' | 'imageOffsetX' | 'imageOffsetY'>,
  ew: number, eh: number, iw: number, ih: number,
): { source: Rect; dest: Rect } {
  const imgAspect = iw / ih;
  const slotAspect = ew / eh;

  let sx: number, sy: number, sw: number, sh: number;
  if (imgAspect > slotAspect) {
    // image wider than slot → crop sides
    sh = ih;
    sw = ih * slotAspect;
    sx = (iw - sw) / 2;
    sy = 0;
  } else {
    // image taller than slot → crop top/bottom
    sw = iw;
    sh = iw / slotAspect;
    sx = 0;
    sy = (ih - sh) / 2;
  }

  // Apply cropArea offset if present
  if (el.cropArea) {
    const ca = el.cropArea;
    sx = ca.x * iw;
    sy = ca.y * ih;
    sw = ca.width * iw;
    sh = ca.height * ih;
  }

  const s = el.imageScale || 1;
  const dw = ew * s;
  const dh = eh * s;
  const dx = (ew - dw) / 2 + ((el.imageOffsetX || 0) / 100) * ew;
  const dy = (eh - dh) / 2 + ((el.imageOffsetY || 0) / 100) * eh;
  return { source: [sx, sy, sw, sh], dest: [dx, dy, dw, dh] };
}
