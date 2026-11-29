import type { ImageElement } from '../../types';

/** [x, y, w, h] */
export type Rect = [number, number, number, number];

/** The fields that place a picture; cropArea may be partial in hand-written JSON. */
export type ImagePlacement = Pick<ImageElement, 'imageScale' | 'imageOffsetX' | 'imageOffsetY'> & {
  cropArea?: Partial<NonNullable<ImageElement['cropArea']>>;
};

/** Where an image element's picture comes from and where it goes, as the server renderer
    (backend/render/renderer.py image_rects) computes it; both are checked against
    backend/tests/fixtures/image_crop_cases.json.
    - source, in image pixels: object-fit cover, or the element's cropArea (fractions of the image);
    - dest, in pixels of the element's own ew x eh box: imageScale about the centre (0/unset = 1),
      imageOffsetX/Y in percent of the box (Canvas.tsx's translate(%) scale() on the <img>). */
export function imageRects(
  el: ImagePlacement,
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
  // (missing fields default like the server's ca.get: x/y 0, width/height 1)
  if (el.cropArea) {
    const ca = el.cropArea;
    sx = (ca.x ?? 0) * iw;
    sy = (ca.y ?? 0) * ih;
    sw = (ca.width ?? 1) * iw;
    sh = (ca.height ?? 1) * ih;
  }

  const s = el.imageScale || 1;
  const dw = ew * s;
  const dh = eh * s;
  const dx = (ew - dw) / 2 + ((el.imageOffsetX || 0) / 100) * ew;
  const dy = (eh - dh) / 2 + ((el.imageOffsetY || 0) / 100) * eh;
  return { source: [sx, sy, sw, sh], dest: [dx, dy, dw, dh] };
}

/** CSS for the editor's <img> (Canvas.tsx), so it shows what imageRects / the server draw.
    Without a cropArea: object-fit cover (composer.css) plus translate(%) scale() — the <img> is
    the box's size, so translate % is % of the box. With a cropArea, the cropped part of the
    picture is stretched over the dest rect (as the server resizes the crop) and the rest of the
    picture is clipped away; all lengths are % of the box, so no natural size is needed. */
export function imageCss(
  el: ImagePlacement,
): Record<string, string> {
  const s = el.imageScale || 1;
  const ox = el.imageOffsetX || 0;
  const oy = el.imageOffsetY || 0;
  const ca = el.cropArea;
  if (!ca) {
    return { transform: `translate(${ox}%, ${oy}%) scale(${s})`, transformOrigin: 'center center' };
  }
  const cx = ca.x ?? 0, cy = ca.y ?? 0;
  const cw = ca.width || 1, ch = ca.height || 1;
  // dest rect of the crop, in % of the box (imageRects' dest / box * 100)
  const dx = (1 - s) * 50 + ox, dy = (1 - s) * 50 + oy, dw = s * 100, dh = s * 100;
  const pct = (v: number) => `${+v.toFixed(4)}%`;
  return {
    position: 'absolute',
    maxWidth: 'none',
    objectFit: 'fill',
    width: pct(dw / cw),
    height: pct(dh / ch),
    left: pct(dx - (cx / cw) * dw),
    top: pct(dy - (cy / ch) * dh),
    clipPath: `inset(${pct(cy * 100)} ${pct((1 - cx - cw) * 100)} ${pct((1 - cy - ch) * 100)} ${pct(cx * 100)})`,
  };
}
