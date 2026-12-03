import { tipsHook } from '../../hooks/useTips';

// Tooltip text for the Create wizard, keyed by control. Shown on hover/keyboard
// focus by components/tooltip/TooltipLayer via a data-tip attribute.
// The Chinese text is in zh/wizard.ts (loaded with the zh translations).
const en = {
  stepper: 'Jump to this step. Later steps unlock as your comic takes shape.',
  startOver: 'Start a new comic. This one stays saved in Showcase.',
  back: 'Go back a step. Nothing you entered is lost.',
  next: 'Save this step and continue',
  story: {
    name: 'The comic\'s title. You can change it later.',
    importFile: 'Load your story from a .md or .txt file (UTF-8, UTF-16 or GBK). You can also drop the file on the box.',
    writerPrompt: 'Show a prompt for ChatGPT, Claude or another AI, so it writes your story as a comic script this wizard reads well',
    copyPrompt: 'Copy the prompt to the clipboard',
    castAdd: 'Use {name} from your library in this comic',
    castRemove: 'Stop using {name} in this comic',
    swapPick: 'Choose a library character to take {name}\'s place everywhere in the story',
    swapAdd: 'Add a name the wizard did not spot, then pick who replaces it',
    swapApply: 'Rewrite the story with the chosen characters. Whole words only, so "Ann" leaves "Anna" alone.',
    swapUndo: 'Put the story and cast back as they were before the swap',
    text: 'Your story in plain words: who, where, what happens. A few paragraphs are enough.',
    length: 'How many panels the AI aims for: short (1-2) to long (10+)',
    rtl: 'Manga order: panels and bubbles read from right to left',
    ltr: 'Western order: panels and bubbles read from left to right',
    withAI: 'Let the AI split your story into panels (needs an LLM in Settings → API). You can edit them next.',
    manual: 'Skip the AI and write each panel yourself on the next step',
    resume: 'Open this project in the wizard and carry on where it left off',
  },
  panels: {
    up: 'Move this panel one place earlier',
    down: 'Move this panel one place later',
    remove: 'Delete this panel',
    scene: 'What the picture shows: place, people, action. This becomes the image prompt.',
    characters: 'Who appears, separated by commas. Their descriptions from the Look step are added to the picture.',
    addCharacter: 'Add {name} to this panel',
    shot: 'Camera distance: wide shows the scene, close-up shows a face. Splash gets a whole page.',
    dialogue: 'One line per speech bubble. Write "Name: line" so the bubble points at the speaker.',
    add: 'Add an empty panel at the end',
  },
  look: {
    preset: 'Use this art style. You can still edit the text below.',
    previewAll: 'Draw a small sample picture for every style that has none yet: your image model, the same scene and the same seed.',
    preview: 'Draw a sample picture of this style with your image model',
    redraw: 'Draw this sample again, e.g. after changing the model or its settings',
    previewFailed: 'The last preview failed:',
    style: 'Style words added to every picture, e.g. "watercolor, muted colors"',
    tags: 'Pick this for SDXL-style models (Illustrious, NoobAI) that understand short keywords',
    prose: 'Pick this for models that read full sentences (Qwen Image, Flux)',
    appearance: 'How this character looks, added to every panel they are in. Hair, eyes, clothes keep them consistent.',
    renderChar: 'Draw {name} alone in the chosen art style and model, from the look above (or the library look), to check the style suits them. Nothing is added to the comic.',
    model: 'This art style was tuned on that model, so this comic is drawn with it. Your default model stays as it is for everything else.',
    sampling: 'This art style\'s model wants these sampling steps and CFG scale, so this comic is drawn with them. Settings keep theirs for everything else.',
    useDefaultModel: 'Draw this comic with the model, steps and CFG chosen in Settings instead',
    appearanceLibrary: '{name} is in your character library: leave this empty to use its look, LoRA and sheet. Text here replaces the look in this comic only.',
  },
  art: {
    generate: 'Draw every panel that has no picture yet with SwarmUI. You can leave the tab while it works.',
    redo: 'Draw this panel again with a new random seed (the number that varies the picture)',
  },
  pages: {
    perPage: 'Most panels on one page. Splash panels always get a page of their own.',
    dynamic: 'Slant the panel borders for a more dramatic, cinematic page',
    build: 'Lay the drawn panels out on pages and add speech bubbles from the dialogue. Rebuilding replaces the pages.',
  },
  finish: {
    coverTitle: 'Title printed on the cover page',
    subtitle: 'Optional second line, e.g. "Episode 1"',
    cover: 'Put a cover page first, using your first picture with this title',
    pageNumbers: 'Print a number at the bottom of each page (not on the cover)',
    pdf: 'Download the comic as one PDF file',
    zip: 'Download every page as a PNG image, packed in a ZIP',
    composer: 'Open the pages in the Composer to move bubbles, swap pictures or change layouts by hand',
    newComic: 'Start a new comic from the first step. This one stays saved in Showcase.',
  },
};

export default en;

/** This file's tips in the current language. */
export const useWizardTips = tipsHook('wizard', en);
