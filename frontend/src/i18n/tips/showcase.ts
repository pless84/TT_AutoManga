import { tipsHook } from '../../hooks/useTips';

// Tooltip text for the Showcase tab, keyed by control. Shown on hover/keyboard
// focus by components/tooltip/TooltipLayer via a data-tip attribute.
// The Chinese text is in zh/showcase.ts (loaded with the zh translations).
const en = {
  // comics list
  allComics: 'Back to the list of all comics',
  viewComics: 'Show every comic',
  viewCollections: 'Show series: comics grouped as episodes',
  pageNumbers: 'Stamp page numbers on PDFs exported from this list. The first page (the cover) stays unnumbered.',
  newComic: 'Create an empty comic. For a guided start, use the Create tab instead.',
  rating: 'Content rating. Default follows Settings; Mature allows adult content, and only for characters known to be adults.',
  view: 'Read this comic page by page',
  edit: 'Open this comic in the Composer (replaces the pages open there)',
  exportPdf: 'Download this comic as a PDF',
  delete: 'Delete this comic for good (you are asked to confirm)',
  projectName: 'Name of the new comic',
  create: 'Create the empty comic and open it in the other tabs',
  matureReveal: 'Show this cover. It stays visible until you close this browser tab.',
  // reader
  readerPrev: 'Previous page (← key)',
  readerNext: 'Next page (→ key)',
  readerBack: 'Back to all comics',
  readerEdit: 'Open this comic in the Composer to change it',
  // collections
  newCollection: 'Start a series: group comics as episodes to read and export as one book',
  autoGroup: 'Group comics named like "Title — Episode 1" into series. Series you edited yourself are left alone.',
  openCollection: 'Open this series to reorder, add or export its episodes',
  allCollections: 'Back to all series',
  addEpisodes: 'Add more comics to the end of this series',
  editCollection: 'Rename this series or change its description',
  exportCollection: 'Export every episode as one book, with an optional cover and title pages',
  deleteCollection: 'Delete this series. The comics in it are kept.',
  dismiss: 'Dismiss this message',
  collectionName: 'Name of the series, shown on its cover and title pages',
  collectionDescription: 'Optional note about the series, shown when you open it',
  saveCollection: 'Save the series name and description',
  pickProject: 'Tick to add this comic to the series',
  addPicked: 'Add the ticked comics as episodes at the end of the series',
  // episode rows
  dragEpisode: 'Drag to change the episode order',
  moveUp: 'Move this episode one place earlier',
  moveDown: 'Move this episode one place later',
  setCover: "Use this episode's first page as the art of the series cover",
  viewEpisode: 'Read this episode',
  editEpisode: 'Open this episode in the Composer',
  exportEpisode: 'Download this episode alone as a PDF',
  removeEpisode: 'Take this comic out of the series. The comic itself is kept.',
  // collection export dialog
  closeDialog: 'Close this dialog',
  format: 'PDF: one file to read. ZIP: one PNG image per page. Or both.',
  scale: 'Resolution: 1 = 600×900 px per page, 2 = double. Higher is sharper but slower and bigger (0.5 to 8).',
  imageFormat: 'Compact stores PDF pages as JPEG (quality 85): looks the same, about a tenth of the size. Lossless keeps every pixel (PNG) for print shops that ask for it. ZIP pages stay PNG either way.',
  exportPageNumbers: 'Number the pages straight through all episodes. The cover is not numbered.',
  titlePages: 'Put a page before each episode with the series name, the episode subtitle and a thumbnail',
  exportCover: 'Add a generated page 1: the series name over the chosen cover page',
  startExport: 'Render every page in the background. Only one series export can run at a time.',
};

export default en;

/** This file's tips in the current language. */
export const useShowcaseTips = tipsHook('showcase', en);
