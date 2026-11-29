import { useState, useEffect } from 'react';

/**
 * Detects the natural aspect ratio of an image (data URL or remote URL) and
 * returns a CSS `aspect-ratio` value (e.g. `"768 / 1216"`). While the image
 * has not been loaded yet (or when no src is provided), `fallback` is used so
 * the placeholder box keeps a sensible default shape.
 */
export function useImageAspectRatio(src: string | undefined, fallback: string = '2 / 3'): string {
  const [ratio, setRatio] = useState<string>(fallback);

  useEffect(() => {
    if (!src) return; // No image to measure - render path below returns fallback.
    const img = new Image();
    img.onload = () => {
      if (img.naturalWidth > 0 && img.naturalHeight > 0) {
        setRatio(`${img.naturalWidth} / ${img.naturalHeight}`);
      }
    };
    img.src = src;
  }, [src]);

  // Derive the no-src case during render instead of setState-in-effect.
  return src ? ratio : fallback;
}
