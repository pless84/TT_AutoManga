import { describe, expect, it } from 'vitest';
import { flattenTips, placeTip, withId } from './tooltipLogic';
import common from '../../i18n/tips/common';
import wizard from '../../i18n/tips/wizard';
import storyboard from '../../i18n/tips/storyboard';
import characters from '../../i18n/tips/characters';
import prompt from '../../i18n/tips/prompt';
import assets from '../../i18n/tips/assets';
import composer from '../../i18n/tips/composer';
import showcase from '../../i18n/tips/showcase';
import comics from '../../i18n/tips/comics';
import settings from '../../i18n/tips/settings';
import { zhTips } from '../../i18n/tips/zh';

const vp = { width: 1000, height: 700 };
const tip = { width: 200, height: 40 };

describe('placeTip', () => {
  it('goes above, centred on the element', () => {
    expect(placeTip({ top: 300, left: 400, width: 100, height: 30 }, tip, vp)).toEqual({ top: 252, left: 350, side: 'top' });
  });
  it('goes below when there is no room above', () => {
    expect(placeTip({ top: 10, left: 400, width: 100, height: 30 }, tip, vp)).toMatchObject({ top: 48, side: 'bottom' });
  });
  it('stays inside the viewport at the edges', () => {
    expect(placeTip({ top: 300, left: 0, width: 20, height: 20 }, tip, vp).left).toBe(8);
    expect(placeTip({ top: 300, left: 990, width: 10, height: 20 }, tip, vp).left).toBe(792);
    expect(placeTip({ top: 0, left: 400, width: 100, height: 700 }, tip, vp).top).toBe(652);
  });
});

describe('withId', () => {
  it('adds and removes one id, keeping the others', () => {
    expect(withId(null, 't', true)).toBe('t');
    expect(withId('a t b', 't', true)).toBe('a b t');
    expect(withId('a t', 't', false)).toBe('a');
    expect(withId('', 't', false)).toBe('');
  });
});

describe('tip text', () => {
  it('has the same non-empty keys in every language', () => {
    const en = flattenTips({ common, wizard, storyboard, characters, prompt, assets, composer, showcase, comics, settings });
    const zh = flattenTips(zhTips);
    expect(Object.keys(zh).sort()).toEqual(Object.keys(en).sort());
    for (const [k, v] of Object.entries({ ...en, ...zh })) {
      expect(typeof v === 'string' && v.trim().length > 0, k).toBe(true);
    }
  });
});
