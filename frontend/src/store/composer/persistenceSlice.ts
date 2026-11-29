import type { StateCreator } from 'zustand';
import { makePage } from './templates';
import { api, ApiError } from '../../api/client';
import type { ComposerSaveResult, ComposerStore } from './types';
import type { ComposerPage } from '../../types';

/** Bumped whenever a project's pages are loaded; in-flight saves check it. */
let loadGeneration = 0;
/** Bumped per loadProject call so only the latest response is applied. */
let loadSeq = 0;
/** The loaded project had no stored pages: the page list began as a
    client-only blank placeholder the server has never seen, so a partial
    save naming it would be a 409. Full saves until one has succeeded. */
let serverMissingPages = false;
/** Saves run one after another (each needs the previous one's base). */
let saveChain: Promise<ComposerSaveResult> = Promise.resolve('skipped');

/** The autosave body: only the pages that changed or were added since the
    last save (pages are immutable, so a changed page is a new object), plus
    the full page order; deletions are the ids missing from it. Without a
    saved state to diff against (or when forced) every page is sent. */
export function composerSaveBody(pages: ComposerPage[], saved: ComposerPage[] | null,
  base: string | null, force = false) {
  if (!saved || force) return { pages, base };
  const savedById = new Map(saved.map(p => [p.id, p]));
  return {
    changed: pages.filter(p => savedById.get(p.id) !== p),
    order: pages.map(p => p.id),
    base,
  };
}

type PersistenceSlice = Pick<ComposerStore,
  'projectId' | 'projectName' | 'pagesBase' | '_savedPages' | 'saveConflict' | 'loadProjectPages'
  | 'loadProject' | 'setProjectMeta' | 'savePages'>;

/** The project the pages belong to: load its pages, save them back with conflict detection. */
export const createPersistenceSlice: StateCreator<ComposerStore, [], [], PersistenceSlice> = (set, get) => ({
  projectId: null,
  projectName: null,
  pagesBase: null,
  _savedPages: null,
  saveConflict: false,

  loadProjectPages: (project, pagesBase) => {
    const loaded = project.composerPages ?? [];
    const pages = loaded.length > 0 ? loaded : [makePage('blank', 0)];
    loadGeneration++;
    serverMissingPages = loaded.length === 0;
    set({
      pages,
      currentPageId: pages[0]?.id || null,
      selectedElementId: null,
      editingElementId: null,
      _past: [],
      _future: [],
      _lastCommitKey: null,
      projectId: project.id,
      projectName: project.name ?? null,
      pagesBase,
      // the blank placeholder page isn't worth saving until it's edited
      _savedPages: pages,
      saveConflict: false,
      imagePickerRequest: null,
    });
  },

  loadProject: async (projectId) => {
    const seq = ++loadSeq;
    const data = await api.get<{ project?: Parameters<ComposerStore['loadProjectPages']>[0]; pagesBase?: unknown } | null>(
      `/api/projects/load/${encodeURIComponent(projectId)}`);
    if (!data?.project) throw new Error('project not found');
    // a newer load started meanwhile: its result wins
    if (seq !== loadSeq) return;
    get().loadProjectPages(data.project, typeof data.pagesBase === 'string' ? data.pagesBase : null);
  },

  setProjectMeta: ({ projectId, projectName, pagesBase, savedPages = null }) => {
    if (projectId !== get().projectId) loadGeneration++;
    // savedPages were just stored by the server (null already means a full save)
    serverMissingPages = false;
    set({ projectId, projectName, pagesBase, _savedPages: savedPages, saveConflict: false });
  },

  savePages: ({ force = false } = {}) => {
    const run = async (): Promise<ComposerSaveResult> => {
      const { projectId, pages, pagesBase, _savedPages, saveConflict } = get();
      if (!projectId || saveConflict) return saveConflict ? 'conflict' : 'skipped';
      if (!force && pages === _savedPages) return 'skipped';
      const gen = loadGeneration;
      try {
        // an error status is an answer here (409 = changed elsewhere); only a network failure throws
        const res = await api.put<{ success?: boolean; base?: unknown } | null>(
          `/api/projects/${encodeURIComponent(projectId)}/composer-pages`,
          { json: composerSaveBody(pages, _savedPages, pagesBase, force || serverMissingPages) },
        ).then(data => ({ status: 200, data }), (e: unknown) => {
          if (e instanceof ApiError) return { status: e.status, data: null };
          throw e;
        });
        // the composer switched projects while this was in flight: drop it
        if (gen !== loadGeneration || get().projectId !== projectId) return 'skipped';
        if (res.status === 409) {
          set({ saveConflict: true });
          return 'conflict';
        }
        const data = res.data;
        if (!data?.success) return 'error';
        serverMissingPages = false;
        set({
          pagesBase: typeof data.base === 'string' ? data.base : get().pagesBase,
          _savedPages: pages,
        });
        return 'saved';
      } catch {
        return 'error';
      }
    };
    // serialize: each save must carry the base returned by the previous one
    const p = saveChain.then(run, run);
    saveChain = p.catch(() => 'error');
    return p;
  },
});
