import { tipsHook } from '../../hooks/useTips';

// Tooltip text for the Composer tab, keyed by control. Shown on hover/keyboard
// focus by components/tooltip/TooltipLayer via a data-tip attribute.
// The Chinese text is in zh/composer.ts (loaded with the zh translations).
const en = {
  // page list
  duplicatePage: 'Copy this page, with everything on it, right after it',
  deletePage: 'Delete this page (the last page cannot be deleted)',
  addPage: 'Add an empty page at the end',
  autoPages: 'Saves, then builds new pages from the project\'s drawn panels, 4 per page, with speech bubbles. Adds to the existing pages.',

  // tools
  select: 'Select, move and resize things on the page. Drag corner handles to reshape a frame.',
  split: 'Drag a line across a frame to cut it in two with a gutter. On an empty page it makes two frames.',
  text: 'Click the page to place a text box (titles, captions, sound effects). Double-click it to type.',
  bubble: 'Click the page to place a speech bubble in the style chosen next to this. Double-click it to type.',
  bubbleType: {
    speech: 'Normal speech: an oval balloon with a tail',
    thought: 'Thinking: a cloud with small circles instead of a tail',
    shout: 'Shouting: a spiky burst',
    whisper: 'Whispering: a dashed outline',
    narration: 'Narration or captions: a box with no tail, for scene changes like "Next morning…"',
    'inner-voice': 'Inner voice: unspoken thoughts in a softer balloon',
  },

  // layouts and extras
  template: 'Apply a panel layout to this page. It replaces everything on the page, pictures and bubbles too (Undo brings them back).',
  addFrame: 'Add a new empty frame to this page',
  addImage: 'Add a free-floating image on top of everything, not clipped to a frame. Good for characters breaking out of panels.',
  sfx: 'Add a sound effect word (BOOM, 轰…) as large outlined text',
  saveTemplate: 'Save this page\'s frame layout (no images) to reuse on other pages',
  manageTemplates: 'Your saved layouts: delete ones you no longer need',
  deleteTemplate: 'Delete this saved layout',

  // history, zoom, saving
  undo: 'Undo the last change (Ctrl+Z)',
  redo: 'Redo the change you undid (Ctrl+Shift+Z)',
  zoomOut: 'Zoom out',
  zoomIn: 'Zoom in',
  save: 'Save the pages to Showcase now. Changes are also saved automatically.',
  export: 'Download the pages as a PNG, PDF or ZIP of images',
  exportPng: 'Only the page you are looking at, as one PNG image',
  exportPdf: 'All pages as one PDF, ready to read or print',
  exportZip: 'All pages as separate PNG images in a ZIP file',
  reload: 'Load the newer pages from the server. Unsaved changes here are lost.',
  dismiss: 'Hide this message',
  cancelTool: 'Stop placing and go back to the Select tool',
  closeDialog: 'Close without saving',
  projectName: 'The name the comic gets in Showcase',
  templateName: 'A name to find this layout by in the layout list',

  // properties: page-wide
  frameBorder: 'Thickness of the black border around every frame on this page',
  frameBorderDefault: 'Reset the frame border to the standard 1.5 px',
  snapToEdge: 'Line up frames near the page edge with it, leaving an even 2% margin',
  gap: 'How wide the gutter between touching frames should be, in % of the page',
  gapApply: 'Open up an even gutter between frames that touch. Frames keep their place; touching edges shrink.',

  // properties: any element
  x: 'Distance from the left page edge, in % of the page width',
  y: 'Distance from the top page edge, in % of the page height',
  width: 'Width in % of the page width',
  height: 'Height in % of the page height',
  rotation: 'Rotation in degrees; negative turns it counter-clockwise',
  deleteElement: 'Remove this from the page (Undo brings it back)',

  // properties: frames and images
  cornersReset: 'Make the frame a plain rectangle again',
  cornerX: 'Move this corner sideways, in % of the frame\'s own width. Slanted corners give a more dynamic panel.',
  cornerY: 'Move this corner up or down, in % of the frame\'s own height',
  replaceImage: 'Pick another picture for this frame',
  offsetReset: 'Centre the picture in the frame again',
  offsetX: 'Shift the picture inside the frame left or right, in % of the frame width',
  offsetY: 'Shift the picture inside the frame up or down, in % of the frame height',
  scaleReset: 'Back to the original size',
  scale: 'Zoom the picture inside its frame: 1 = fit, above 1 crops in closer',

  // properties: bubbles
  tail: {
    top: 'Tail under the bubble, pointing down: for a speaker below the bubble',
    bottom: 'Tail on top of the bubble, pointing up: for a speaker above it',
    left: 'No tail is drawn for this side; use "Point tail" to aim sideways',
    right: 'No tail is drawn for this side; use "Point tail" to aim sideways',
  },
  pointTail: 'Aim a pointed tail at any spot: drag the orange handle to the speaker\'s mouth. Not for narration boxes.',
  tailX: 'Where the tail points, across: % of the bubble\'s width (0 = left edge, 100 = right edge, beyond = outside)',
  tailY: 'Where the tail points, down: % of the bubble\'s height (100 = bottom edge, beyond = below the bubble)',
  bubbleAlign: 'Line up the text in the bubble to the left, centre or right',
  stars: 'Write *word* to set that word in bold slanted emphasis (horizontal text only)',
  direction: 'Horizontal lines, or vertical columns read right to left (best for Chinese and Japanese)',
  bubbleFontSize: 'Text size in pixels on a standard 600×900 page; exports scale it up',
  bgColor: 'Fill colour inside the bubble',
  borderColor: 'Outline colour of the bubble',

  // properties: text
  textFontSize: 'Text size in pixels on a standard 600×900 page; exports scale it up',
  outline: 'Outline around each letter, 0-20 px. Use a thick one for sound effects.',
  fontWeight: 'Normal or bold letters',
  textAlign: 'Line up the text to the left, centre or right',
  fontColor: 'Colour of the letters',

  // canvas
  tailHandle: 'Drag to aim the tail at the speaker',
  addSlotImage: 'Put a picture in this frame',

  // image picker
  closePicker: 'Close without choosing a picture',
  fromPanels: 'Pictures drawn for this project\'s panels',
  fromArchive: 'Every image you have saved, sorted in folders',
  folder: 'Show the images of one archive folder',
  upload: 'Use a picture from your computer',
};

export default en;

/** This file's tips in the current language. */
export const useComposerTips = tipsHook('composer', en);
