import type { ComposerPage, ComposerElement, BubbleType, SavedTemplate } from '../../types';

export type ComposerSaveResult = 'saved' | 'conflict' | 'error' | 'skipped';

export interface ComposerStore {
  pages: ComposerPage[];
  currentPageId: string | null;
  selectedElementId: string | null;
  /** Text/bubble element whose content is being edited inline (if any). */
  editingElementId: string | null;
  activeTool: 'select' | 'text' | 'bubble' | 'crop' | 'split';
  activeBubbleType: BubbleType;
  zoom: number;

  /** User-saved templates loaded from backend (`/api/composer/templates/`). */
  userTemplates: SavedTemplate[];

  /** Snapshots of `pages` before each change (oldest first). */
  _past: ComposerPage[][];
  /** Snapshots undone and available for redo (most recent last). */
  _future: ComposerPage[][];
  _lastCommitKey: string | null;
  _lastCommitAt: number;

  /**
   * Project the composer is editing. Lives in the store (not component
   * state) so it survives tab switches; set whenever a project's pages load.
   */
  projectId: string | null;
  projectName: string | null;
  /** Server hash of the project's composerPages the local copy is based on. */
  pagesBase: string | null;
  /** The pages reference last known to be persisted (autosave skips it). */
  _savedPages: ComposerPage[] | null;
  /** Set when the server rejected a save because pages changed elsewhere. */
  saveConflict: boolean;

  addPage: (templateId?: string) => void;
  removePage: (pageId: string) => void;
  setCurrentPage: (pageId: string) => void;
  duplicatePage: (pageId: string) => void;
  reorderPages: (fromIdx: number, toIdx: number) => void;
  applyTemplateToPage: (pageId: string, templateId: string) => void;
  /** Apply a user-saved template (by id) to the given page. */
  applyUserTemplate: (pageId: string, templateId: string) => void;

  addElement: (element: ComposerElement) => void;
  updateElement: (elementId: string, updates: Partial<ComposerElement>) => void;
  removeElement: (elementId: string) => void;
  selectElement: (elementId: string | null) => void;
  setEditingElement: (elementId: string | null) => void;
  convertSlotToImage: (elementId: string, src: string) => void;

  /** Add a new blank image-slot at canvas center, selecting it. */
  addFrame: () => void;
  /**
   * Cut one rectangular frame (image-slot) into two along a page-space
   * axis line, leaving a gutter. Returns the two new element ids, or null
   * when the element isn't splittable / the cut falls outside.
   */
  splitFrame: (elementId: string, axis: 'x' | 'y', cutPct: number,
               gutterPct?: number) => [string, string] | null;
  /**
   * Empty-canvas variant: drag a line on an empty page and it becomes the
   * gutter between two new frames spanning the page.
   */
  createSplitPair: (axis: 'x' | 'y', cutPct: number,
                    gutterPct?: number, marginPct?: number) => [string, string] | null;
  /**
   * Add a new blank page-image (breakout image) at canvas center, selecting it.
   * Page-image is a free-floating image that is not part of any template — it
   * can be deformed, dragged, and scaled independently. It starts without a
   * src; the caller is expected to open the ImagePicker (or set src directly)
   * immediately after.
   */
  addPageImage: () => void;
  /**
   * Apply auto-gap to all image-slot/image elements on the current page.
   * For each pair of frames whose bounding boxes share a touching edge
   * (within tolerance), shrink each side by gapPercent/2 along that axis.
   * Corners are preserved relative to the (now smaller) bounding box,
   * so existing quadrilateral shapes stay visually intact.
   */
  autoGap: (gapPercent: number) => void;
  /** Apply a frame-border width to every image-slot / image on the current page. */
  setAllFrameBorders: (width: number) => void;
  /**
   * Snap all image-slot / image / page-image frames so edges near the page
   * boundary become parallel to the boundary at the given margin.
   * Only edges whose both endpoints are within margin+2% of the canvas edge
   * are adjusted. Edge-adjacent y-coordinates are NOT changed — only the x
   * (for left/right) or y (for top/bottom) coordinate is unified.
   */
  snapFramesToEdge: (margin?: number) => void;

  setActiveTool: (tool: ComposerStore['activeTool']) => void;
  setActiveBubbleType: (bt: BubbleType) => void;
  setZoom: (zoom: number) => void;

  undo: () => void;
  redo: () => void;
  /** Replace all pages and reset undo history + selection. */
  setPages: (pages: ComposerPage[]) => void;
  /**
   * Record the current pages as an undo step before a change. With a `key`
   * (e.g. `prop:<elementId>:<field>`), repeated calls within COALESCE_MS
   * collapse into one step so a slider drag / typing burst undoes at once.
   */
  commit: (key?: string) => void;
  /** Alias of `commit()` kept for existing callers. */
  _pushHistory: () => void;

  /**
   * Load a project's pages into the composer: sets identity + base, adds a
   * blank page if the project has none, resets history and selection.
   */
  loadProjectPages: (project: { id: string; name?: string | null; composerPages?: ComposerPage[] | null },
                     pagesBase: string | null) => void;
  /** Fetch a project from the server and load its pages. Throws on failure. */
  loadProject: (projectId: string) => Promise<void>;
  /**
   * Adopt a project identity for the current pages (e.g. after "Save as"
   * created a new project). `savedPages` marks those pages as persisted.
   */
  setProjectMeta: (meta: { projectId: string | null; projectName: string | null; pagesBase: string | null;
                           savedPages?: ComposerPage[] | null }) => void;
  /**
   * Save only the composer pages of the current project (with `base` for
   * conflict detection). Saves are serialized; a save never runs against a
   * project other than the one it started for.
   */
  savePages: (opts?: { force?: boolean }) => Promise<ComposerSaveResult>;

  /** Load all user-saved templates from backend, store into `userTemplates`. */
  loadUserTemplates: () => Promise<void>;
  /**
   * Save the current page's geometry as a new user template.
   * Image payload is stripped — the saved template contains slots only.
   * Returns the new template id on success.
   */
  saveAsUserTemplate: (name: string) => Promise<string | null>;
  /** Delete a user-saved template by id (backend + local state). */
  deleteUserTemplate: (templateId: string) => Promise<void>;

  /**
   * Transient request to open the ImagePicker for a frame element. The Canvas
   * component watches this and renders the picker when set. Once an image is
   * selected (or the picker is dismissed), the value resets to `null`.
   * - `kind: 'slot'`        — fill an existing image-slot (converts to image)
   * - `kind: 'pageImage'`   — set src on a page-image element
   * - `kind: 'newPageImage'`— call addPageImage first, then open picker for it
   */
  imagePickerRequest: { kind: 'slot' | 'pageImage' | 'newPageImage'; id: string } | null;
  openImagePicker: (req: { kind: 'slot' | 'pageImage' | 'newPageImage'; id: string }) => void;
  closeImagePicker: () => void;
}
