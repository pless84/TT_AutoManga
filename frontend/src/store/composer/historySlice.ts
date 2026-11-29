import type { StateCreator } from 'zustand';
import type { ComposerStore } from './types';

/** Max undo steps kept. Entries share structure with the live pages
 *  (pages/elements are replaced immutably), so each step is cheap. */
const HISTORY_LIMIT = 50;
/** Continuous edits (slider drags, typing) on the same key within this
 *  window coalesce into a single undo step. */
const COALESCE_MS = 500;

type HistorySlice = Pick<ComposerStore,
  '_past' | '_future' | '_lastCommitKey' | '_lastCommitAt' | 'commit' | '_pushHistory' | 'undo'
  | 'redo' | 'setPages'>;

/** Undo/redo: snapshots of `pages` before each change, coalesced per key. */
export const createHistorySlice: StateCreator<ComposerStore, [], [], HistorySlice> = (set, get) => ({
  _past: [],
  _future: [],
  _lastCommitKey: null,
  _lastCommitAt: 0,

  commit: (key) => {
    const { pages, _past, _lastCommitKey, _lastCommitAt } = get();
    const now = Date.now();
    if (key && key === _lastCommitKey && now - _lastCommitAt < COALESCE_MS) {
      // same burst: the step recorded at its start already covers it
      set({ _lastCommitAt: now });
      return;
    }
    const past = _past.length >= HISTORY_LIMIT
      ? [..._past.slice(_past.length - HISTORY_LIMIT + 1), pages]
      : [..._past, pages];
    set({ _past: past, _future: [], _lastCommitKey: key ?? null, _lastCommitAt: now });
  },

  _pushHistory: () => get().commit(),

  undo: () => {
    const { _past, _future, pages, currentPageId } = get();
    if (_past.length === 0) return;
    const prev = _past[_past.length - 1];
    set({
      pages: prev,
      _past: _past.slice(0, -1),
      _future: [..._future, pages],
      _lastCommitKey: null,
      selectedElementId: null,
      editingElementId: null,
      currentPageId: prev.some(p => p.id === currentPageId) ? currentPageId : (prev[0]?.id ?? null),
    });
  },

  redo: () => {
    const { _past, _future, pages, currentPageId } = get();
    if (_future.length === 0) return;
    const next = _future[_future.length - 1];
    set({
      pages: next,
      _past: [..._past, pages],
      _future: _future.slice(0, -1),
      _lastCommitKey: null,
      selectedElementId: null,
      editingElementId: null,
      currentPageId: next.some(p => p.id === currentPageId) ? currentPageId : (next[0]?.id ?? null),
    });
  },

  setPages: (pages) => {
    set({
      pages,
      currentPageId: pages[0]?.id || null,
      selectedElementId: null,
      _past: [],
      _future: [],
      _lastCommitKey: null,
    });
  },
});
