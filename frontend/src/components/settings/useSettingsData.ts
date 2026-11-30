import { useState, useEffect, useEffectEvent } from 'react';
import { useProjectStore } from '../../store/projectStore';
import { useTranslation, fill } from '../../hooks/useTranslation';
import { api, ApiError } from '../../api/client';
import type { AppSettings, ContentRating } from '../../types';
import type { IpAdapterSettings, TrainingSettings } from './ReferenceTrainingSettings';

const DEFAULT_IPADAPTER: IpAdapterSettings = {
  ipadapterPreset: 'PLUS (high strength)',
  ipadapterWeightType: 'prompt is more important',
  ipadapterEnd: 0.7,
};
const DEFAULT_TRAINING: Omit<TrainingSettings, 'host' | 'baseModel'> = {
  toolkitDir: '~/ai-toolkit', python: 'venv/bin/python',
  loraFolder: 'Comics', sampling: false, resolution: [512, 768], cacheTextEmbeddings: false,
};

/** GET /api/settings/ as the server sends it (older files use the short swarmui names). */
interface ServerSettings {
  api?: Partial<AppSettings['api']>;
  swarmui?: Partial<AppSettings['swarmui']> & Partial<IpAdapterSettings> & {
    model?: string; loras?: AppSettings['swarmui']['currentLoras']; steps?: number; cfgScale?: number;
    width?: number; height?: number; samplerName?: string;
  };
  defaults: AppSettings['defaults'];
  language?: string;
  content?: { defaultRating?: string };
  training?: Partial<TrainingSettings> | null;
}

/** The props of a section that edits the unsaved settings. */
export interface SettingsSectionProps {
  localSettings: AppSettings;
  setLocalSettings: (s: AppSettings) => void;
}

/** The SwarmUI section's "Test connection" button. */
export interface SwarmUITestProps {
  isTestingSwarmUI: boolean;
  swarmUIStatus: boolean | null;
  testSwarmUIConnection: () => void;
}

/** The Settings tab's data: the unsaved settings, loaded from and saved to /api/settings/. */
export function useSettingsData() {
  const { settings, setSettings } = useProjectStore();
  const { t } = useTranslation();
  const [localSettings, setLocalSettings] = useState<AppSettings>(settings);
  const [isSaving, setIsSaving] = useState(false);
  const [isTestingSwarmUI, setIsTestingSwarmUI] = useState(false);
  const [swarmUIStatus, setSwarmUIStatus] = useState<boolean | null>(null);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [ipadapter, setIpadapter] = useState<IpAdapterSettings>(DEFAULT_IPADAPTER);
  // null until the server sent it: never save placeholder trainer settings
  const [training, setTraining] = useState<TrainingSettings | null>(null);
  // settings.content.defaultRating; null until loaded (never saved unloaded)
  const [defaultRating, setDefaultRating] = useState<ContentRating | null>(null);

  const loadOnOpen = useEffectEvent(() => { loadSettings(); });
  useEffect(() => {
    loadOnOpen();
  }, []);

  const loadSettings = async () => {
    try {
      const data = await api.get<ServerSettings>('/api/settings/');
      const loadedSwarmui = data.swarmui || {};
      const loadedSettings: AppSettings = {
        api: {
          ...data.api,
          thinking: data.api?.thinking !== false,
          visionModel: data.api?.visionModel || '',
        } as AppSettings['api'],
        swarmui: {
          address: loadedSwarmui.address || 'http://127.0.0.1:7801',
          activePresetId: loadedSwarmui.activePresetId || '',
          presets: loadedSwarmui.presets || [],
          currentModel: loadedSwarmui.currentModel || loadedSwarmui.model || '',
          currentLoras: loadedSwarmui.currentLoras || loadedSwarmui.loras || [],
          currentSteps: loadedSwarmui.currentSteps || loadedSwarmui.steps || 20,
          currentCfgScale: loadedSwarmui.currentCfgScale || loadedSwarmui.cfgScale || 7,
          currentWidth: loadedSwarmui.currentWidth || loadedSwarmui.width || 512,
          currentHeight: loadedSwarmui.currentHeight || loadedSwarmui.height || 768,
          currentSamplerName: loadedSwarmui.currentSamplerName || loadedSwarmui.samplerName || 'Euler',
          promptSuffix: loadedSwarmui.promptSuffix || loadedSwarmui.promptSuffix || '',
        },
        defaults: data.defaults,
        language: data.language || 'en',
      };
      setLocalSettings(loadedSettings);
      setSettings(loadedSettings);
      setIpadapter({
        ipadapterPreset: loadedSwarmui.ipadapterPreset || DEFAULT_IPADAPTER.ipadapterPreset,
        ipadapterWeightType: loadedSwarmui.ipadapterWeightType || DEFAULT_IPADAPTER.ipadapterWeightType,
        ipadapterEnd: typeof loadedSwarmui.ipadapterEnd === 'number'
          ? loadedSwarmui.ipadapterEnd : DEFAULT_IPADAPTER.ipadapterEnd,
      });
      setDefaultRating(data.content?.defaultRating === 'mature' ? 'mature' : 'sfw');
      setTraining(data.training ? { host: '', baseModel: '', ...DEFAULT_TRAINING, ...data.training } : null);
    } catch (error) {
      console.error('Failed to load settings:', error);
    }
  };

  const handleSave = async () => {
    setIsSaving(true);
    setSaveError('');
    try {
      await api.post('/api/settings/', {
        json: {
          api: localSettings.api,
          swarmui: { ...localSettings.swarmui, ...ipadapter },
          defaults: localSettings.defaults,
          ...(training ? { training } : {}),
          ...(defaultRating ? { content: { defaultRating } } : {}),
          language: localSettings.language,
        },
      });
      setSettings(localSettings);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 2000);
    } catch (error) {
      // a refused save (e.g. a 422 on the trainer settings) names the field
      if (error instanceof ApiError) setSaveError(fill(t.settings.saveFailed, { detail: error.message }));
      else console.error('Failed to save settings:', error);
    } finally {
      setIsSaving(false);
    }
  };

  const handleReset = async () => {
    if (!confirm('Reset all settings to defaults?')) return;

    try {
      await api.post('/api/settings/reset');
      loadSettings();
    } catch (error) {
      console.error('Failed to reset settings:', error);
    }
  };

  const testSwarmUIConnection = async () => {
    setIsTestingSwarmUI(true);
    setSwarmUIStatus(null);

    try {
      const data = await api.get<{ connected: boolean }>('/api/assets/swarmui/test');
      setSwarmUIStatus(data.connected);
    } catch {
      setSwarmUIStatus(false);
    } finally {
      setIsTestingSwarmUI(false);
    }
  };

  return {
    localSettings, setLocalSettings, isSaving, saveSuccess, saveError,
    ipadapter, setIpadapter, training, setTraining, defaultRating, setDefaultRating,
    isTestingSwarmUI, swarmUIStatus, testSwarmUIConnection, handleSave, handleReset,
  };
}
