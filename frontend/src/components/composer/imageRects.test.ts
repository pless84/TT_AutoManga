import { describe, it, expect } from 'vitest';
import { imageRects, imageCss } from './imageRects';
import type { ImagePlacement } from './imageRects';

// the same fixture pytest checks backend/render/renderer.py image_rects against
import fixtureJson from '../../../../backend/tests/fixtures/image_crop_cases.json';

interface CropCase {
  name: string;
  box: [number, number];
  image: [number, number];
  element: ImagePlacement;
  expect: { source: number[]; dest: number[] };
}
const cases = (fixtureJson as unknown as { cases: CropCase[] }).cases;

const close = (a: number[], b: number[]) =>
  a.forEach((v, i) => expect(Math.abs(v - b[i])).toBeLessThan(1e-4));

describe('imageRects matches the shared fixture', () => {
  it('has cases', () => expect(cases.length).toBeGreaterThanOrEqual(10));
  for (const c of cases) {
    it(c.name, () => {
      const { source, dest } = imageRects(c.element, c.box[0], c.box[1], c.image[0], c.image[1]);
      close(source, c.expect.source);
      close(dest, c.expect.dest);
    });
  }
});

describe('imageCss (the editor <img>) shows the same rects', () => {
  it('without a cropArea: translate(%) scale() on a box-sized img', () => {
    expect(imageCss({ imageOffsetX: 5, imageOffsetY: -3, imageScale: 1.5 }).transform)
      .toBe('translate(5%, -3%) scale(1.5)');
    expect(imageCss({ imageScale: 0 }).transform).toBe('translate(0%, 0%) scale(1)');
  });

  for (const c of cases.filter(k => k.element.cropArea)) {
    it(`cropped part lands on dest: ${c.name}`, () => {
      const css = imageCss(c.element);
      const n = (v: string) => parseFloat(v);
      const ca = { x: 0, y: 0, width: 1, height: 1, ...c.element.cropArea };
      const [bw, bh] = c.box;
      const { dest } = imageRects(c.element, bw, bh, c.image[0], c.image[1]);
      // crop region of the img, in % of the box
      const left = n(css.left) + ca.x * n(css.width);
      const top = n(css.top) + ca.y * n(css.height);
      close([left, top, ca.width * n(css.width), ca.height * n(css.height)],
        [dest[0] / bw * 100, dest[1] / bh * 100, dest[2] / bw * 100, dest[3] / bh * 100]);
      const inset = css.clipPath.match(/-?[\d.]+/g)!.map(Number);
      close(inset, [ca.y * 100, (1 - ca.x - ca.width) * 100, (1 - ca.y - ca.height) * 100, ca.x * 100]);
    });
  }
});
