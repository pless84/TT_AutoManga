import { tipsHook } from '../../hooks/useTips';

// Tooltip text for the Assets tab, keyed by control. Shown on hover/keyboard
// focus by components/tooltip/TooltipLayer via a data-tip attribute.
// The Chinese text is in zh/assets.ts (loaded with the zh translations).
const en = {
  natural: 'Draw with the sentence-style prompts from the Prompt Lab (for Qwen, Flux and similar models)',
  tags: 'Draw with the keyword-tag prompts from the Prompt Lab (for SDXL, Illustrious and similar models)',
  viewGenerated: 'This project\'s panels and their pictures',
  viewArchive: 'Your library of saved images, sorted into folders',
  generateAll: 'Draw every panel that has no picture yet, one after another',
  status: 'Whether SwarmUI, the image generator, is reachable. If not, start it and check its address in Settings.',
  // panel slot
  upload: 'Use your own image for this panel. Replaces its current picture.',
  generate: 'Draw this panel with SwarmUI. Replaces its current picture.',
  archive: 'Save a copy of this picture to the Archive library',
  // archive
  sortFolders: 'Order the folder groups',
  newFolder: 'Create a new folder',
  allFolders: 'Show images from every folder',
  group: 'Show the folders in this group',
  folder: 'Show the images in this folder',
  renameFolder: 'Rename this folder',
  groupFolder: 'Put this folder in a group. Leave empty to ungroup it.',
  downloadFolder: 'Download every image in this folder as a ZIP',
  deleteFolder: 'Delete this folder and all images in it (asks first)',
  openImage: 'View this image full size',
  deleteImage: 'Delete this image from the archive (asks first)',
  moveImage: 'Move this image to another folder',
  closePreview: 'Close the preview',
};

export default en;

/** This file's tips in the current language. */
export const useAssetsTips = tipsHook('assets', en);
