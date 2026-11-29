import type { StateCreator } from 'zustand';
import type { ComposerStore } from './types';

type UiSlice = Pick<ComposerStore,
  'selectedElementId' | 'editingElementId' | 'activeTool' | 'activeBubbleType' | 'zoom'
  | 'selectElement' | 'setEditingElement' | 'setActiveTool' | 'setActiveBubbleType' | 'setZoom'
  | 'imagePickerRequest' | 'openImagePicker' | 'closeImagePicker'>;

/** Editor UI state: selection, inline editing, the active tool, zoom and the image picker request. */
export const createUiSlice: StateCreator<ComposerStore, [], [], UiSlice> = (set, get) => ({
  selectedElementId: null,
  editingElementId: null,
  activeTool: 'select',
  activeBubbleType: 'speech',
  zoom: 0.6,
  imagePickerRequest: null,

  selectElement: (elementId) => set({ selectedElementId: elementId }),
  setEditingElement: (elementId) => set({ editingElementId: elementId }),

  setActiveTool: (tool) => set({ activeTool: tool }),
  setActiveBubbleType: (bt) => set({ activeBubbleType: bt }),
  setZoom: (zoom) => set({ zoom: Math.max(0.15, Math.min(3, zoom)) }),

  openImagePicker: (req) => {
    if (req.kind === 'newPageImage') {
      // Create the page-image first, then request the picker for the new id.
      get().addPageImage();
      // addPageImage synchronously sets selectedElementId to the new id.
      const newId = get().selectedElementId;
      if (newId) {
        set({ imagePickerRequest: { kind: 'pageImage', id: newId } });
      } else {
        set({ imagePickerRequest: { kind: 'pageImage', id: req.id } });
      }
    } else {
      set({ imagePickerRequest: req });
    }
  },

  closeImagePicker: () => set({ imagePickerRequest: null }),
});
