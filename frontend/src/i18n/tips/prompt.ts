import { tipsHook } from '../../hooks/useTips';

// Tooltip text for the Prompt Lab tab, keyed by control. Shown on hover/keyboard
// focus by components/tooltip/TooltipLayer via a data-tip attribute.
// The Chinese text is in zh/prompt.ts (loaded with the zh translations).
const en = {
  natural: 'Write prompts as full sentences, for models like Qwen Image or Flux',
  tags: 'Write prompts as comma-separated keywords, for SDXL models like Illustrious or NoobAI',
  generateAll: 'Let the AI write a prompt for every panel at once. Replaces existing prompts of this style.',
  panel: 'Choose which panel to work on. Its scene is loaded as the input.',
  import: 'Paste prompts written elsewhere as JSON and add them to panels',
  input: 'The scene description the AI turns into an image prompt. Edit it freely first.',
  generate: 'Ask the AI to turn the input into a prompt for the selected panel',
  output: 'The prompt sent to the image model. Edit it by hand if you like, then Save.',
  negative: 'Things the picture should avoid, e.g. "blurry, extra fingers". Optional.',
  seed: 'A number that fixes the random variation: the same seed and prompt give the same picture. Empty = random.',
  randomSeed: 'Pick a new random seed',
  removeBG: 'Draw the picture with a transparent background, e.g. a character to place over other art',
  copy: 'Copy the prompt to the clipboard',
  save: 'Store this prompt, negative prompt, seed and background setting on the selected panel',
  edit: 'Load this panel into the editor above',
  importJson: 'One entry per panel: "panel" (number), "positive" (prompt), optional "negative" and "seed"',
  copyExample: 'Copy the example JSON to see the expected format',
  importConfirm: 'Add these prompts to the matching panels',
};

export default en;

/** This file's tips in the current language. */
export const usePromptTips = tipsHook('prompt', en);
