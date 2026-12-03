import { create } from 'zustand';
import { persist, type PersistStorage, type StorageValue } from 'zustand/middleware';
import type { Panel, Project, AppSettings, TabId, Character } from '../types';
import { api } from '../api/client';

/** localStorage for the persisted slice, written at most every WRITE_MS: every
 *  set() (each updatePanel while typing, each generated image) would otherwise
 *  serialize and write all panels. The latest value is kept in memory, read
 *  back from there, and written when the page is hidden or closed. */
const WRITE_MS = 500;

/** Panels as the UI needs them: every panel has a `prompt` object. Panels
 *  written through the agent API (or an old file) may lack one, and the
 *  Prompt Lab / generation read `panel.prompt.turbo` straight away. */
export function withPrompt<T extends { prompt?: unknown }>(panels: T[] | null | undefined): (T & { prompt: Panel['prompt'] })[] {
  return (panels || []).map((p) => (p.prompt && typeof p.prompt === 'object' && !Array.isArray(p.prompt)
    ? p : { ...p, prompt: {} })) as (T & { prompt: Panel['prompt'] })[];
}
const pendingWrites = new Map<string, unknown>();
let writeTimer: ReturnType<typeof setTimeout> | null = null;

export function flushPersistedWrites() {
  if (writeTimer) clearTimeout(writeTimer);
  writeTimer = null;
  for (const [name, value] of pendingWrites) {
    try { localStorage.setItem(name, JSON.stringify(value)); } catch { /* full or blocked: keep the in-memory state */ }
  }
  pendingWrites.clear();
}

function throttledStorage<S>(): PersistStorage<S> {
  return {
    getItem: (name) => {
      if (pendingWrites.has(name)) return pendingWrites.get(name) as StorageValue<S>;
      try {
        const raw = localStorage.getItem(name);
        return raw ? (JSON.parse(raw) as StorageValue<S>) : null;
      } catch { return null; }
    },
    setItem: (name, value) => {
      pendingWrites.set(name, value);
      writeTimer ??= setTimeout(flushPersistedWrites, WRITE_MS);
    },
    removeItem: (name) => {
      pendingWrites.delete(name);
      try { localStorage.removeItem(name); } catch { /* blocked */ }
    },
  };
}

if (typeof window !== 'undefined') {
  window.addEventListener('pagehide', flushPersistedWrites);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') flushPersistedWrites();
  });
}

interface ProjectStore {
  currentProject: Project | null;
  panels: Panel[];
  characters: Character[];
  activeTab: TabId;
  settings: AppSettings;
  isLoading: boolean;
  promptMode: 'turbo' | 'tags';
  composerProjectId: string | null;
  generatingPanels: string[];

  setCurrentProject: (project: Project | null) => void;
  setComposerProjectId: (id: string | null) => void;
  setPanels: (panels: Panel[]) => void;
  addPanel: (panel: Panel) => void;
  updatePanel: (id: string, updates: Partial<Panel>) => void;
  removePanel: (id: string) => void;
  reorderPanels: (panels: Panel[]) => void;
  setActiveTab: (tab: TabId) => void;
  setSettings: (settings: AppSettings) => void;
  setLoading: (loading: boolean) => void;
  updatePanelImage: (id: string, image: string) => void;
  updatePanelPrompt: (id: string, prompt: Partial<Panel['prompt']>) => void;
  setCharacters: (characters: Character[]) => void;
  addCharacter: (character: Character) => void;
  updateCharacter: (id: string, updates: Partial<Character>) => void;
  removeCharacter: (id: string) => void;
  extractCharactersFromPanels: () => Character[];
  setPromptMode: (mode: 'turbo' | 'tags') => void;
  startGenerating: (panelId: string) => void;
  stopGenerating: (panelId: string) => void;
  loadProjectWithImages: (projectId: string) => Promise<void>;
}

const defaultSettings: AppSettings = {
  api: {
    endpoint: 'https://api.openai.com/v1',
    api_key: '',
    model: 'gpt-4o-mini',
    visionModel: '',
    temperature: 0.7,
    max_tokens: 4096,
    thinking: true,
    storyboard_system_prompt: '',
    prompt_system_prompt: '',
    storyboardPresets: [],
    promptPresets: [],
  },
  swarmui: {
    address: 'http://127.0.0.1:7801',
    activePresetId: '',
    presets: [],
    currentModel: '',
    currentLoras: [],
    currentSteps: 20,
    currentCfgScale: 7,
    currentWidth: 512,
    currentHeight: 768,
    currentSamplerName: 'Euler',
    promptSuffix: '',
  },
  defaults: {
    detailLevel: 3,
    autoSaveInterval: 60,
    exportQuality: 'high',
  },
  language: 'en',
};

export const useProjectStore = create<ProjectStore>()(
  persist(
    (set, get) => ({
      currentProject: null,
      panels: [],
      characters: [],
      activeTab: 'wizard',   // new users start in the guided flow
      settings: defaultSettings,
      isLoading: false,
      promptMode: 'turbo',
      composerProjectId: null,

      // The backend is the source of truth for a project's panels. Panel ids
      // repeat across projects (panel_1…, p01-01…), so filling a missing image
      // from whatever panel was in the store leaked one comic's art into
      // another (and the old load path then saved it there).
      setCurrentProject: (project) => {
        set({ currentProject: project, panels: withPrompt(project?.panels) });
      },

      loadProjectWithImages: async (projectId: string) => {
        try {
          const data = await api.get<{ project?: Project }>(`/api/projects/load/${projectId}`);
          if (data.project) {
            set({ currentProject: data.project, panels: withPrompt(data.project.panels as Panel[]) });
          }
        } catch {
          // offline load failed: keep whatever is already in the store
        }
      },

      generatingPanels: [],

      startGenerating: (panelId) => set((state) => ({
        generatingPanels: state.generatingPanels.includes(panelId)
          ? state.generatingPanels
          : [...state.generatingPanels, panelId],
      })),

      stopGenerating: (panelId) => set((state) => ({
        generatingPanels: state.generatingPanels.filter((id) => id !== panelId),
      })),
      
      setPanels: (panels) => set({ panels: withPrompt(panels) }),
      
      addPanel: (panel) => set((state) => ({ panels: [...state.panels, panel] })),
      
      updatePanel: (id, updates) => set((state) => ({
        panels: state.panels.map((p) => (p.id === id ? { ...p, ...updates } : p)),
      })),
      
      removePanel: (id) => set((state) => ({
        panels: state.panels.filter((p) => p.id !== id),
      })),
      
      reorderPanels: (panels) => set({ panels }),
      
      setActiveTab: (activeTab) => set({ activeTab }),
      
      setSettings: (settings) => set({ settings }),
      
      setLoading: (isLoading) => set({ isLoading }),
      
      updatePanelImage: (id, image) => set((state) => ({
        panels: state.panels.map((p) => (p.id === id ? { ...p, image } : p)),
      })),
      
      updatePanelPrompt: (id, prompt) => set((state) => ({
        panels: state.panels.map((p) => (p.id === id ? { ...p, prompt: { ...p.prompt, ...prompt } } : p)),
      })),
      
      setCharacters: (characters) => set({ characters }),
      
      addCharacter: (character) => set((state) => ({ characters: [...state.characters, character] })),
      
      updateCharacter: (id, updates) => set((state) => ({
        characters: state.characters.map((c) => (c.id === id ? { ...c, ...updates } : c)),
      })),
      
      removeCharacter: (id) => set((state) => ({
        characters: state.characters.filter((c) => c.id !== id),
      })),
      
      extractCharactersFromPanels: () => {
        const panels = get().panels;
        const charMap = new Map<string, Character>();
        
        panels.forEach((panel) => {
          panel.characters?.forEach((charName) => {
            if (!charMap.has(charName)) {
              charMap.set(charName, {
                id: `char_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
                name: charName,
                // not the panel's dialogue: that is a line someone says, not who they are
                description: '',
                sourcePanelIds: [panel.id],
                createdAt: new Date().toISOString(),
                updatedAt: new Date().toISOString(),
              });
            } else {
              const existing = charMap.get(charName)!;
              if (!existing.sourcePanelIds.includes(panel.id)) {
                existing.sourcePanelIds.push(panel.id);
              }
            }
          });
        });
        
        return Array.from(charMap.values());
      },

      setPromptMode: (promptMode) => set({ promptMode }),

      setComposerProjectId: (id) => set({ composerProjectId: id }),
    }),
    {
      name: 'automanga-storage',
      // the backend has the project; this keeps UI preferences and an unsaved
      // storyboard's text (no images) across a reload, written throttled
      storage: throttledStorage(),
      // a stored storyboard from before panels always had a prompt
      merge: (persisted, current) => {
        const p = (persisted || {}) as Partial<ProjectStore>;
        return { ...current, ...p, panels: p.panels ? withPrompt(p.panels) : current.panels };
      },
      partialize: (state) => ({
        settings: state.settings,
        activeTab: state.activeTab,
        characters: state.characters?.map((c) => {
          const { image: _image, ...charData } = c;
          return charData;
        }),
        promptMode: state.promptMode,
        panels: state.panels?.map((p) => {
          const { image: _image, ...panelData } = p;
          return panelData;
        }),
      }),
    }
  )
);
