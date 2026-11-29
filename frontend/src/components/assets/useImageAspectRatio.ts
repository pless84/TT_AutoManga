import { useState, type SyntheticEvent } from 'react';

/**
 * The natural aspect ratio of the image an <img> shows, as a CSS
 * `aspect-ratio` value (e.g. `"768 / 1216"`), read from the <img>'s own load
 * event (no second download). Until it has loaded (or without a src),
 * `fallback` keeps the placeholder box a sensible shape. A thumbnail has the
 * same ratio as its full image.
 */
export function useImageAspectRatio(src: string | undefined, fallback: string = '2 / 3') {
  const [measured, setMeasured] = useState<{ src: string; ratio: string } | null>(null);
  const onLoad = (e: SyntheticEvent<HTMLImageElement>) => {
    const img = e.currentTarget;
    if (src && img.naturalWidth > 0 && img.naturalHeight > 0) {
      setMeasured({ src, ratio: `${img.naturalWidth} / ${img.naturalHeight}` });
    }
  };
  // a ratio measured for another src no longer applies
  const aspectRatio = src && measured?.src === src ? measured.ratio : fallback;
  return { aspectRatio, onLoad };
}
