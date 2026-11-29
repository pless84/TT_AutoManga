import { describe, expect, it } from 'vitest';
import { thumbUrl } from './thumbs';

describe('thumbUrl', () => {
  it('rewrites asset and archive URLs', () => {
    expect(thumbUrl('/api/assets/file/abc123', 256)).toBe('/api/assets/file/abc123?w=256');
    expect(thumbUrl('/api/assets/file/abc123?w=512', 128)).toBe('/api/assets/file/abc123?w=128');
    expect(thumbUrl('/api/archive/images/9f-2a_b/serve', 512)).toBe('/api/archive/images/9f-2a_b/serve?w=512');
  });

  it('leaves everything else alone', () => {
    const data = 'data:image/png;base64,iVBORw0KGgo=';
    expect(thumbUrl(data, 256)).toBe(data);
    expect(thumbUrl('blob:http://x/1', 256)).toBe('blob:http://x/1');
    expect(thumbUrl('/api/comics/scripts/a/panel/p01-01.png', 256)).toBe('/api/comics/scripts/a/panel/p01-01.png');
    expect(thumbUrl('/api/assets/file/../x', 256)).toBe('/api/assets/file/../x');
    expect(thumbUrl('', 256)).toBeUndefined();
    expect(thumbUrl(null, 256)).toBeUndefined();
    expect(thumbUrl(undefined, 256)).toBeUndefined();
  });
});
