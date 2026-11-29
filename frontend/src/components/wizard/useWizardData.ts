import { useCallback, useEffect, useEffectEvent, useState } from 'react';
import { useProjectStore } from '../../store/projectStore';
import { api } from '../../api/client';
import {
  DEFAULT_STATE, readSavedState, writeSavedState, type StepId, type WizardState,
  type LibraryCharacter,
} from './wizardLogic';
import type { WizardProject } from './wizardShared';

/** The wizard's data: its saved state, the project it works on (GET /api/agent/projects/<id>), the character
    library, and run() for a step's action (busy label, error line). */
export function useWizardData() {
  const setCurrentProject = useProjectStore(s => s.setCurrentProject);

  const [state, setState] = useState<WizardState>(readSavedState);
  const [project, setProject] = useState<WizardProject | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const update = useCallback((patch: Partial<WizardState>) => {
    setState(s => ({ ...s, ...patch }));
  }, []);
  useEffect(() => { writeSavedState(state); }, [state]);

  const refresh = useCallback(async (id = state.projectId) => {
    if (!id) { setProject(null); return null; }
    try {
      const data = await api.get<{ project: WizardProject }>(`/api/agent/projects/${encodeURIComponent(id)}`);
      setProject(data.project);
      setCurrentProject(data.project);   // the expert tabs see the same project
      return data.project;
    } catch (e) {
      // the project was deleted elsewhere: start over instead of failing every step
      if (String(e).includes('not found')) setState({ ...DEFAULT_STATE });
      else setError(String((e as Error).message || e));
      return null;
    }
  }, [state.projectId, setCurrentProject]);

  // once on open, with the saved project; later loads are asked for by the steps
  const refreshOnOpen = useEffectEvent(() => { void refresh(); });
  useEffect(() => { refreshOnOpen(); }, []);

  // the Characters tab's library: picked on Story, offered on Panels, shown on Look
  const [library, setLibrary] = useState<LibraryCharacter[]>([]);
  useEffect(() => {
    api.get<LibraryCharacter[]>('/api/characters/')
      .then(list => setLibrary(Array.isArray(list) ? list.filter(c => c?.name?.trim()) : []))
      .catch(() => setLibrary([]));
  }, []);

  const goTo = (step: StepId) => { setError(null); update({ step }); };

  const run = async (label: string, fn: () => Promise<void>) => {
    setBusy(label);
    setError(null);
    try { await fn(); } catch (e) { setError(String((e as Error).message || e)); } finally { setBusy(null); }
  };

  return { state, setState, update, project, setProject, error, setError, busy, refresh, library, goTo, run };
}
