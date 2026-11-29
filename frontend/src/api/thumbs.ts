/** Grid thumbnails: the server makes a WebP of an asset or archive image at
    128, 256 or 512 px wide (`?w=`), never upscaled, cached for good.
    For image grids and avatars only — the Composer canvas and exports keep
    the full image. */

export type ThumbWidth = 128 | 256 | 512;

const THUMBABLE = /^(\/api\/assets\/file\/[A-Za-z0-9_-]+|\/api\/archive\/images\/[A-Za-z0-9_-]+\/serve)(?:\?[^#]*)?$/;

/** `src` as a thumbnail URL when it is an asset or archive image; anything
    else (a data URL, a blob, another URL) is returned as it is. */
export function thumbUrl(src: string, w: ThumbWidth): string;
export function thumbUrl(src: string | null | undefined, w: ThumbWidth): string | undefined;
export function thumbUrl(src: string | null | undefined, w: ThumbWidth): string | undefined {
  if (!src) return undefined;
  const m = THUMBABLE.exec(src);
  return m ? `${m[1]}?w=${w}` : src;
}
