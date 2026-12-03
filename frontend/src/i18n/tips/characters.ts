import { tipsHook } from '../../hooks/useTips';

// Tooltip text for the Characters tab (CharacterTab + TrainingPanel), keyed by
// control. Shown on hover/keyboard focus by components/tooltip/TooltipLayer via
// a data-tip attribute. The Chinese text is in zh/characters.ts (loaded with the zh translations).
const en = {
  // library list
  newChar: 'Add a new character to the library and open it for editing',
  templates: 'Show or hide ready-made characters you can start from',
  useTemplate: 'Add a copy of this template to your library',
  migrate: 'Move sheet images stored inside the library file into the asset store. Safe to run more than once.',
  card: 'Open this character',
  addFromStoryboard: 'Create a library entry for every character named on your storyboard panels',
  // edit form
  name: 'The name used on panels. It must match the name in a panel\'s characters list to be applied.',
  description: 'Notes for you: personality, role, backstory. Not sent to the image model.',
  appearance: 'How they look, e.g. "white hair, blue eyes, blue kimono". Added to every panel prompt they appear in.',
  appearanceProse: 'The same look written as sentences, used instead of Appearance when a project writes prose prompts (the Painted graphic novel style, Z-Image, Qwen). Empty: Appearance is used there too.',
  lora: 'A LoRA is a small add-on model trained on this character. Its trigger word and weight are added when they appear.',
  loraWeight: 'How strongly the LoRA applies. 0.8 is a good start; panels with several characters use 60% of it.',
  loraTrigger: 'The word the LoRA was trained on. Added to the prompt to activate it; leave empty to use the default.',
  age: 'Whole years. Under 18, or unknown, keeps every panel with this character SFW, even in Mature projects.',
  refWeight: 'How strongly the sheet image guides panels where this character is alone (IP-Adapter). Off = not used; 0.5 is a good start.',
  save: 'Save the changes to the library',
  saveAsTemplate: 'Save name, description and appearance as a reusable template',
  cancel: 'Discard the changes',
  // detail view
  edit: 'Change name, appearance, LoRA, age and reference settings',
  remove: 'Delete this character from the library (asks first)',
  generateSheet: 'Paint a character sheet from the appearance description with SwarmUI. Replaces the current sheet.',
  uploadSheet: 'Use your own image as this character\'s sheet. Replaces the current sheet.',
  // LoRA training
  datasetName: 'Folder name for the training images (letters, numbers, dashes)',
  trigger: 'A made-up word, e.g. "sfnova", that the trained LoRA will respond to',
  createDataset: 'Create an empty training set for this character',
  uploadImages: 'Add images of this character to the training set',
  importPanels: 'Copy the open project\'s panel images into the training set',
  genCount: 'How many training images to paint',
  generateImages: 'Paint training images from the appearance in varied poses, angles and expressions (no LoRA used)',
  stopGenerating: 'Stop painting after the current image',
  deleteImage: 'Remove this image from the training set',
  steps: 'Training length. More steps learn more detail but take longer; 1500 is the usual setting.',
  start: 'Start training the LoRA on the training machine. Needs at least the minimum number of images.',
  stop: 'Stop the training job running on the training machine',
  copy: 'Copy the line that uses this LoRA in a .comic script',
};

export default en;

/** This file's tips in the current language. */
export const useCharactersTips = tipsHook('characters', en);
