import { create } from 'zustand';
import type { ComposerStore } from './composer/types';
import { createHistorySlice } from './composer/historySlice';
import { createPagesSlice } from './composer/pagesSlice';
import { createElementsSlice } from './composer/elementsSlice';
import { createUiSlice } from './composer/uiSlice';
import { createPersistenceSlice } from './composer/persistenceSlice';
import { createUserTemplatesSlice } from './composer/userTemplatesSlice';

export { TEMPLATES } from './composer/templates';
export type { ComposerSaveResult } from './composer/types';

/** The Composer's store, composed of slices (store/composer/*): pages, elements, history, UI,
    persistence and user templates. One store, so a slice's actions see the others' state. */
export const useComposerStore = create<ComposerStore>()((...a) => ({
  ...createPagesSlice(...a),
  ...createElementsSlice(...a),
  ...createHistorySlice(...a),
  ...createUiSlice(...a),
  ...createPersistenceSlice(...a),
  ...createUserTemplatesSlice(...a),
}));

/** Edits that only live in memory: a project's pages since the last save, or any edit
    of a composition that has no project yet. */
export function hasUnsavedPages(s: Pick<ComposerStore, 'projectId' | 'pages' | '_savedPages' | '_past'>): boolean {
  return s.projectId ? s.pages.length > 0 && s.pages !== s._savedPages : s._past.length > 0;
}

// the store outlives the Composer tab (App unmounts inactive tabs), so the guard lives here
if (typeof window !== 'undefined') {
  window.addEventListener('beforeunload', (e) => {
    if (!hasUnsavedPages(useComposerStore.getState())) return;
    e.preventDefault();
    e.returnValue = '';   // older browsers want it set to show the prompt
  });
}
