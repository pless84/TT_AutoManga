import { useEffect, useSyncExternalStore } from 'react';
import { useProjectStore } from '../store/projectStore';
import { loadTranslations, subscribeTranslations, tipsFor } from '../i18n';
import type { Tips } from '../i18n/tips';

/**
 * A tips file's hook: `export const useStoryboardTips = tipsHook('storyboard', en)`,
 * then `data-tip={tip.generate}`. English (bundled with the file) until the
 * current language's tips arrive with its translations, then a re-render.
 */
export function tipsHook<K extends keyof Tips>(name: K, en: Tips[K]): () => Tips[K] {
  return function useNamedTips() {
    const language = useProjectStore((state) => state.settings.language) || 'en';
    const tips = useSyncExternalStore(subscribeTranslations, () => tipsFor(language));
    useEffect(() => {
      if (language !== 'en') loadTranslations(language).catch(console.error);
    }, [language]);
    return tips?.[name] ?? en;
  };
}
