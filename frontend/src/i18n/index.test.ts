import { describe, expect, it, vi } from 'vitest';
import { en, loadTranslations, subscribeTranslations, tipsFor, translationsFor } from '.';

describe('translations', () => {
  it('has English at once and loads Chinese on demand', async () => {
    expect(translationsFor('en')).toBe(en);
    expect(translationsFor('zh')).toBe(en);   // not loaded yet: English stands in
    expect(translationsFor('fr')).toBe(en);   // unknown: English
    expect(tipsFor('zh')).toBeUndefined();     // tips arrive with the translations
    expect(tipsFor('en')).toBeUndefined();     // English tips live in each tab's file

    const listener = vi.fn();
    const unsubscribe = subscribeTranslations(listener);
    const zh = await loadTranslations('zh');
    unsubscribe();

    expect(listener).toHaveBeenCalledTimes(1);
    expect(zh.tabs.storyboard).toBe('分镜');
    expect(translationsFor('zh')).toBe(zh);
    expect(tipsFor('zh')?.common.tour).toBe('快速了解这个页面的导览');
    await expect(loadTranslations('zh')).resolves.toBe(zh);   // once
  });
});
