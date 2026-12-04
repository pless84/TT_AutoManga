import { tipsHook } from '../../hooks/useTips';

// Tooltip text for the Storyboard tab, keyed by control. Shown on hover/keyboard
// focus by components/tooltip/TooltipLayer via a data-tip attribute.
// The Chinese text is in zh/storyboard.ts (loaded with the zh translations).
const en = {
  story: 'Paste a chapter or a few paragraphs, or drop a .md/.txt file here. The AI splits it into panels.',
  detail: 'Fewer, broader panels on the left; more, finer panels on the right. A comic script (PAGE / PANEL / VISUAL) is read panel for panel, whatever the setting.',
  generate: 'Split the text into panels with the AI model from Settings → API. This replaces the current panels.',
  writerPrompt: 'Show a prompt for ChatGPT, Claude or another AI, so it writes your story as a comic script the storyboard reads well',
  copyWriterPrompt: 'Copy the prompt to the clipboard',
  importFile: 'Load a .md or .txt file into the text box (UTF-8, UTF-16 or GBK). You can also drop it on the box.',
  addPanel: 'Add an empty panel at the end to write yourself',
  drag: 'Drag to change the panel order',
  remove: 'Delete this panel',
  edit: 'Edit the scene and dialogue',
  scene: 'What the picture shows: place, people, action',
  dialogue: 'One line per bubble. Write "Name: line" to mark who speaks.',
  save: 'Keep these changes',
  cancel: 'Discard these changes',
  select: 'Click to see this panel on its page in the preview',
  openInComposer: 'Open this page in the Composer to adjust frames and balloons',
  rebuildPage: 'Letter this page again from the current dialogue. Frames, pictures and sound effects stay; the balloons are replaced.',
  togglePreview: 'Show or hide the page preview',
  retry: 'Load the pages again',
};

export default en;

/** This file's tips in the current language. */
export const useStoryboardTips = tipsHook('storyboard', en);
