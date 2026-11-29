// UI text. English is bundled and renders on first paint; other languages are
// separate chunks loaded on demand (loadTranslations), English standing in
// until they arrive. Components use hooks/useTranslation. A language's chunk
// also carries its tooltip text (tips/), which hooks/useTips reads.
import { en, type TranslationKeys } from './en';
import type { Tips } from './tips';

export { en };
export type { TranslationKeys };
export type Language = 'en' | 'zh';

const loaders: Record<Exclude<Language, 'en'>, () => Promise<{ text: TranslationKeys; tips: Tips }>> = {
  zh: () => import('./zh').then(m => ({ text: m.zh, tips: m.tips })),
};

const loaded: Partial<Record<Language, TranslationKeys>> = { en };
const loadedTips: Partial<Record<Language, Tips>> = {};
const pending: Partial<Record<Language, Promise<TranslationKeys>>> = {};
const listeners = new Set<() => void>();

export const isLanguage = (lang: string): lang is Language => lang === 'en' || lang in loaders;

/** The language's text if it is loaded, else English. */
export function translationsFor(lang: string): TranslationKeys {
  return (isLanguage(lang) && loaded[lang]) || en;
}

/** A loaded language's tooltip text; undefined for English (each tips file has it) or while loading. */
export function tipsFor(lang: string): Tips | undefined {
  return isLanguage(lang) ? loadedTips[lang] : undefined;
}

/** Loads a language's text (once); subscribers are told when it arrives. */
export function loadTranslations(lang: string): Promise<TranslationKeys> {
  if (!isLanguage(lang)) return Promise.resolve(en);
  const have = loaded[lang];
  if (have) return Promise.resolve(have);
  const load = loaders[lang as Exclude<Language, 'en'>];
  pending[lang] ??= load().then(
    ({ text, tips }) => {
      loaded[lang] = text;
      loadedTips[lang] = tips;
      listeners.forEach(l => l());
      return text;
    },
    (e) => {
      delete pending[lang];   // a later call may try again
      throw e;
    },
  );
  return pending[lang];
}

export function subscribeTranslations(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}
