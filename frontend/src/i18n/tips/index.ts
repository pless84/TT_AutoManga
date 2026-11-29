// Tooltip text, one file per tab, English only: each tab's chunk imports its
// own file (common.ts is the app shell's), so first load carries none of the
// other tabs' tips. The Chinese text is in zh/, bundled with ../zh.ts and
// loaded with it (loadTranslations). Components use the use<Name>Tips hook
// exported by each file.
import type common from './common';
import type wizard from './wizard';
import type storyboard from './storyboard';
import type characters from './characters';
import type prompt from './prompt';
import type assets from './assets';
import type composer from './composer';
import type showcase from './showcase';
import type comics from './comics';
import type settings from './settings';

export type Tips = {
  common: typeof common;
  wizard: typeof wizard;
  storyboard: typeof storyboard;
  characters: typeof characters;
  prompt: typeof prompt;
  assets: typeof assets;
  composer: typeof composer;
  showcase: typeof showcase;
  comics: typeof comics;
  settings: typeof settings;
};
