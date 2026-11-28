import type { StateCreator } from 'zustand';
import type { ComposerPage, ComposerTemplate } from '../../types';
import { TEMPLATES, makePage, pageUid, templateToElements, uid } from './templates';
import type { ComposerStore } from './types';

type PagesSlice = Pick<ComposerStore,
  'pages' | 'currentPageId' | 'addPage' | 'removePage' | 'setCurrentPage' | 'duplicatePage'
  | 'reorderPages' | 'applyTemplateToPage' | 'applyUserTemplate'>;

/** The pages and page-level operations (add, remove, duplicate, reorder, apply a template). */
export const createPagesSlice: StateCreator<ComposerStore, [], [], PagesSlice> = (set, get) => ({
  pages: [],
  currentPageId: null,

  addPage: (templateId = 'blank') => {
    const newPage = makePage(templateId, get().pages.length);
    get().commit();
    set(state => ({
      pages: [...state.pages, newPage],
      currentPageId: newPage.id,
      selectedElementId: null,
    }));
  },

  removePage: (pageId) => {
    const { pages, currentPageId } = get();
    if (pages.length <= 1) return;
    get().commit();
    const newPages = pages.filter(p => p.id !== pageId);
    const newCurrentId = currentPageId === pageId
      ? (newPages[0]?.id || null)
      : currentPageId;
    set({ pages: newPages, currentPageId: newCurrentId, selectedElementId: null });
  },

  setCurrentPage: (pageId) => set({ currentPageId: pageId, selectedElementId: null }),

  duplicatePage: (pageId) => {
    const { pages } = get();
    const source = pages.find(p => p.id === pageId);
    if (!source) return;
    get().commit();
    const newPage: ComposerPage = {
      ...JSON.parse(JSON.stringify(source)),
      id: pageUid(),
      name: `${source.name} copy`,
      order: pages.length,
    };
    newPage.elements = newPage.elements.map(el => ({ ...el, id: uid() }));
    set(state => ({
      pages: [...state.pages, newPage],
      currentPageId: newPage.id,
    }));
  },

  reorderPages: (fromIdx, toIdx) => {
    get().commit();
    set(state => {
      const newPages = [...state.pages];
      const [moved] = newPages.splice(fromIdx, 1);
      newPages.splice(toIdx, 0, moved);
      return { pages: newPages.map((p, i) => ({ ...p, order: i })) };
    });
  },

  applyTemplateToPage: (pageId, templateId) => {
    const template = TEMPLATES.find(t => t.id === templateId);
    if (!template) return;
    get().commit();
    const newElements = templateToElements(template);
    set(state => ({
      pages: state.pages.map(p =>
        p.id === pageId
          ? { ...p, templateId, elements: newElements, width: template.width, height: template.height }
          : p
      ),
      selectedElementId: null,
    }));
  },

  applyUserTemplate: (pageId, templateId) => {
    const template = get().userTemplates.find(t => t.id === templateId);
    if (!template) {
      console.warn('[composer] applyUserTemplate: template not found in store', templateId);
      return;
    }
    get().commit();
    // Saved templates only carry geometry (no id/zIndex/locked/visible),
    // so templateToElements' spread-then-augment pattern works on them too.
    const newElements = templateToElements(template as unknown as ComposerTemplate);
    set(state => ({
      pages: state.pages.map(p =>
        p.id === pageId
          ? {
              ...p,
              templateId: `user:${templateId}`,
              elements: newElements,
              width: template.width,
              height: template.height,
            }
          : p
      ),
      selectedElementId: null,
    }));
  },
});
