import type { StateCreator } from 'zustand';
import { makePage } from './templates';
import { api, ApiError } from '../../api/client';
import type { ComposerSaveResult, ComposerStore } from './types';

/** Bumped whenever a project's pages are loaded; in-flight saves check it. */
let loadGeneration = 0;
/** Bumped per loadProject call so only the latest response is applied. */
let loadSeq = 0;
/** Saves run one after another (each needs the previous one's base). */
let saveChain: Promise<ComposerSaveResult> = Promise.resolve('skipped');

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
          `/api/projects/${encodeURIComponent(projectId)}/composer-pages`, { json: { pages, base: pagesBase } },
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
