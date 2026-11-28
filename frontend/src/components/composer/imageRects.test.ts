import { describe, it, expect } from 'vitest';
import { imageRects } from './imageRects';
import type { ImageElement } from '../../types';

// the same fixture pytest checks backend/render/renderer.py image_rects against
import fixtureJson from '../../../../backend/tests/fixtures/image_crop_cases.json';

interface CropCase {
  name: string;
  box: [number, number];
  image: [number, number];
  element: Pick<ImageElement, 'cropArea' | 'imageScale' | 'imageOffsetX' | 'imageOffsetY'>;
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
