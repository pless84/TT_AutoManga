import type { StateCreator } from 'zustand';
import type { ComposerElement, ImageElement, SavedTemplate } from '../../types';
import { api, ApiError } from '../../api/client';
import type { ComposerStore } from './types';

type UserTemplatesSlice = Pick<ComposerStore,
  'userTemplates' | 'loadUserTemplates' | 'saveAsUserTemplate' | 'deleteUserTemplate'>;

/** User-saved templates (/api/composer/templates/). */
export const createUserTemplatesSlice: StateCreator<ComposerStore, [], [], UserTemplatesSlice> = (set, get) => ({
  userTemplates: [],

  loadUserTemplates: async () => {
    try {
      const data = await api.get<SavedTemplate[]>('/api/composer/templates/');
      set({ userTemplates: Array.isArray(data) ? data : [] });
    } catch (err) {
      if (err instanceof ApiError) { console.warn('[composer] loadUserTemplates: HTTP', err.status); return; }
      console.warn('[composer] loadUserTemplates failed:', err);
    }
  },

  saveAsUserTemplate: async (name: string) => {
    const page = get().pages.find(p => p.id === get().currentPageId);
    if (!page) return null;
    const id = `tpl_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
    // Strip image payload + base fields; backend will also re-strip on its end.
    const sanitizedElements = page.elements
      .map(el => {
        // Keep geometry, label, type, corners. Drop src/image-specific bits.
        // (the extra optional fields only exist on some union members, hence
        // the widened pick)
        type ElementBits = Partial<Pick<ImageElement, 'src' | 'originalSrc' | 'cropArea'>>;
        const { id: _id, zIndex: _z, locked: _l, visible: _v,
                src: _s, originalSrc: _os, cropArea: _c,
                ...rest } = el as ComposerElement & ElementBits;
        // Downgrade image elements to empty slots (templates are geometry only).
        if (rest.type === 'image' || rest.type === 'page-image') {
          return { ...rest, type: 'image-slot' as const };
        }
        return rest;
      });
    const payload = {
      id,
      name,
      width: page.width,
      height: page.height,
      elements: sanitizedElements,
    };
    try {
      await api.post('/api/composer/templates/', { json: payload });
      // Refresh local list so the new template shows up immediately.
      await get().loadUserTemplates();
      return id;
    } catch (err) {
      if (err instanceof ApiError) { console.warn('[composer] saveAsUserTemplate: HTTP', err.status, err.body); return null; }
      console.warn('[composer] saveAsUserTemplate failed:', err);
      return null;
    }
  },

  deleteUserTemplate: async (templateId: string) => {
    try {
      await api.del(`/api/composer/templates/${encodeURIComponent(templateId)}`);
      set(state => ({ userTemplates: state.userTemplates.filter(t => t.id !== templateId) }));
    } catch (err) {
      if (err instanceof ApiError) { console.warn('[composer] deleteUserTemplate: HTTP', err.status); return; }
      console.warn('[composer] deleteUserTemplate failed:', err);
    }
  },

});
