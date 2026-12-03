import { tipsHook } from '../../hooks/useTips';

// Tooltip text for the comics tab, keyed by control. Shown on hover/keyboard
// focus by components/tooltip/TooltipLayer via a data-tip attribute.
// The Chinese text is in zh/comics.ts (loaded with the zh translations).
// Controls whose hint already lives in i18n `comics.*` (AI rewrite, batch,
// outline, uncut edition) reuse that text instead of repeating it here.
const en = {
  // script list
  refresh: 'Reload the script list from the Comics folder',
  writerPrompt: 'Show a prompt for ChatGPT, Claude or another AI, so it writes your story as a script this tab converts well',
  copyWriterPrompt: 'Copy the prompt to the clipboard',
  upload: 'Upload .comic, .txt or .md scripts (or drop them on this list). A writer\'s script (PAGE 1 / PANEL 1 / VISUAL: ...) is converted to .comic. An existing script is never overwritten.',
  newScript: 'Create a new, empty script',
  newName: 'File name for the new script: letters, digits, - and _, no extension',
  dismiss: 'Click to dismiss',
  item: 'Open this script: edit it, run it, and see its pages and panels',
  // toolbar
  face: 'A second pass that repaints the face on single-character panels: slower, but sharper faces',
  dryRun: 'Lay out the pages with placeholders: nothing is painted and nothing is sent to AutoManga',
  import: 'Build the AutoManga project from panels already painted; unpainted panels stay empty',
  paint: 'Paint missing or changed panels on SwarmUI, then import. Only one run at a time.',
  stop: 'Stop this run. Panels painted so far are kept.',
  openComposer: 'Open the imported project in the Composer to fine-tune its pages',
  gotoLine: 'Jump to this line in the script',
  // views
  viewScript: 'Edit the script text (• means unsaved changes)',
  viewLog: 'Output of the last run of this script',
  viewPages: 'Pages rendered by the last run',
  viewPanels: 'Every panel with its picture, seed and prompt: repaint panels or try variants',
  save: 'Save the script to the Comics folder (Ctrl+S / ⌘S)',
  // panels view
  selectAll: 'Select or clear every panel, for Repaint or Variants',
  pickPanel: 'Select this panel for Repaint or Variants',
  repaint: 'Paint the selected panels again, even if they are current, then import',
  variants: 'Paint {n} different seeds of each selected panel to choose from. Nothing is imported.',
  applyPinned: 'Put the pinned variants into their panels (no painting), then import',
  promptDetails: 'Show the prompt, negative prompt, model and size used for this panel',
  copyPrompt: 'Copy the prompt',
  copyNegative: 'Copy the negative prompt',
  variantOpen: 'Open this variant full size',
  useSeed: 'Pin this seed in the script (saves it). Apply pinned then uses this picture.',
  useSeedOld: 'Painted from an older prompt: pinning this seed (saves the script) means the panel is painted again',
  // AI rewrite
  aiInstruction: 'Optional extra guidance for the AI (required for Custom). Ctrl+Enter / ⌘Enter runs it.',
  aiRemoveTodo: 'Also remove the block\'s todo marker',
  aiCancel: 'Stop waiting for the AI. Nothing changes.',
  aiRun: 'Send this block to the AI. The script only changes if you accept.',
  aiDiscard: 'Throw this suggestion away; the script stays as it was',
  aiRetry: 'Ask the AI again for a different suggestion',
  aiAccept: 'Replace the block in the editor with this suggestion. Save to keep it.',
  aiAcceptAnyway: 'The suggestion failed the script check. Replace the block anyway (you can fix it by hand).',
  // batch
  batchKind: 'Rewrite the script one scene, page or panel at a time',
  scopeAll: 'Every block in the script',
  scopeUncut: 'Only blocks in the uncut edition (PAGE uncut / PANEL uncut)',
  scopeChosen: 'Only the blocks you tick below',
  batchInstruction: 'Optional guidance sent with every block (required for Custom)',
  batchStart: 'Rewrite the blocks one at a time in the background. Nothing changes until you review and apply.',
  batchStop: 'Stop the batch. Finished suggestions are kept; the block in progress goes back to waiting.',
  batchFilter: 'Show only the blocks with this status',
  acceptPassing: 'Accept every suggestion that passed the script check',
  rejectAll: 'Reject every suggestion that is not applied yet',
  accept: 'Use this suggestion (key: A)',
  reject: 'Skip this suggestion (key: R)',
  // outline
  outlineMode: 'List the script by pages, scenes or panels',
};

export default en;

/** This file's tips in the current language. */
export const useComicsTips = tipsHook('comics', en);
