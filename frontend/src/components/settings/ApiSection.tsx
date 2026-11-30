import { useState } from 'react';
import { FiEye, FiEyeOff } from 'react-icons/fi';
import { useTranslation } from '../../hooks/useTranslation';
import { useSettingsTips } from '../../i18n/tips/settings';
import type { SettingsSectionProps } from './useSettingsData';

/** Settings → OpenAI compatible API: endpoint, key, model, system prompts. */
export function ApiSection({ localSettings, setLocalSettings }: SettingsSectionProps) {
  const { t } = useTranslation();
  const tip = useSettingsTips();
  const [showApiKey, setShowApiKey] = useState(false);

  return (
    <div className="settings-section card" data-tour="settings-api">
      <h4>OpenAI Compatible API</h4>
      <p className="text-sm text-secondary mb-md">
        Configure your AI API endpoint for storyboard and prompt generation
      </p>

      <div className="form-group">
        <label>API Endpoint</label>
        <input data-tip={tip.endpoint}
          className="input"
          type="text"
          value={localSettings.api.endpoint}
          onChange={(e) => setLocalSettings({
            ...localSettings,
            api: { ...localSettings.api, endpoint: e.target.value }
          })}
          placeholder="https://api.openai.com/v1"
        />
      </div>

      <div className="form-group">
        <label>API Key</label>
        <div className="input-with-icon">
          <input data-tip={tip.apiKey}
            className="input"
            type={showApiKey ? 'text' : 'password'}
            value={localSettings.api.api_key}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              api: { ...localSettings.api, api_key: e.target.value }
            })}
            placeholder="sk-..."
          />
          <button data-tip={tip.showKey} aria-label={tip.showKey} 
            className="icon-btn"
            onClick={() => setShowApiKey(!showApiKey)}
          >
            {showApiKey ? <FiEyeOff size={16} /> : <FiEye size={16} />}
          </button>
        </div>
      </div>

      <div className="form-row">
        <div className="form-group">
          <label>{t.settings.model}</label>
          <input data-tip={tip.model}
            className="input"
            type="text"
            value={localSettings.api.model}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              api: { ...localSettings.api, model: e.target.value }
            })}
            placeholder={t.settings.modelPlaceholder}
          />
          <span className="text-xs text-muted">{t.settings.modelHint}</span>
        </div>

        <div className="form-group">
          <label>{t.settings.visionModel}</label>
          <input data-tip={tip.visionModel}
            className="input"
            type="text"
            value={localSettings.api.visionModel}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              api: { ...localSettings.api, visionModel: e.target.value }
            })}
            placeholder={t.settings.visionModelPlaceholder}
          />
          <span className="text-xs text-muted">{t.settings.visionModelHint}</span>
        </div>

        <div className="form-group">
          <label>{t.settings.thinking}</label>
          <label className="toggle-switch">
            <input data-tip={tip.thinking}
              type="checkbox"
              checked={localSettings.api.thinking}
              onChange={(e) => setLocalSettings({
                ...localSettings,
                api: { ...localSettings.api, thinking: e.target.checked }
              })}
            />
            <span className="toggle-slider"></span>
          </label>
          <span className="text-xs text-muted">{t.settings.thinkingHint}</span>
        </div>

        <div className="form-group">
          <label>Temperature</label>
          <input data-tip={tip.temperature}
            className="input"
            type="number"
            min={0}
            max={2}
            step={0.1}
            value={localSettings.api.temperature}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              api: { ...localSettings.api, temperature: parseFloat(e.target.value) }
            })}
          />
          <input data-tip={tip.temperature} 
            type="range" 
            className="slider mt-sm"
            min={0}
            max={2}
            step={0.1}
            value={localSettings.api.temperature}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              api: { ...localSettings.api, temperature: parseFloat(e.target.value) }
            })}
          />
        </div>

        <div className="form-group">
          <label>Max Tokens</label>
          <input data-tip={tip.maxTokens}
            className="input"
            type="number"
            min={100}
            max={10000}
            step={100}
            value={localSettings.api.max_tokens}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              api: { ...localSettings.api, max_tokens: parseInt(e.target.value) }
            })}
          />
        </div>
      </div>

      <div className="form-group mt-md">
        <label>{t.settings.storyboardSystemPrompt}</label>
        <div className="flex gap-sm items-start">
          <select data-tip={tip.storyboardPreset}
            className="input select"
            style={{ minWidth: '160px' }}
            value={localSettings.api.storyboardPresets?.find(p => p.content === localSettings.api.storyboard_system_prompt)?.id || ''}
            onChange={(e) => {
              const presetId = e.target.value;
              if (presetId) {
                const preset = localSettings.api.storyboardPresets?.find(p => p.id === presetId);
                if (preset) {
                  setLocalSettings({ ...localSettings, api: { ...localSettings.api, storyboard_system_prompt: preset.content } });
                }
              }
            }}
          >
            <option value="">— Select preset —</option>
            {(localSettings.api.storyboardPresets || []).map(p => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
          <button data-tip={tip.storyboardPresetSave}
            className="btn btn-secondary"
            style={{ flexShrink: 0, padding: '6px 12px' }}
            onClick={() => {
              const name = prompt('Preset name:');
              if (!name || !localSettings.api.storyboard_system_prompt.trim()) return;
              const newPreset = { id: Date.now().toString(), name, content: localSettings.api.storyboard_system_prompt };
              setLocalSettings({
                ...localSettings,
                api: { ...localSettings.api, storyboardPresets: [...(localSettings.api.storyboardPresets || []), newPreset] }
              });
            }}
          >
            Save Current as Preset
          </button>
          {(localSettings.api.storyboardPresets || []).length > 0 && (
            <button data-tip={tip.storyboardPresetDelete}
              className="btn btn-ghost"
              style={{ color: '#ef4444', flexShrink: 0 }}
              onClick={() => {
                const idToDelete = localSettings.api.storyboardPresets?.find(p => p.content === localSettings.api.storyboard_system_prompt)?.id;
                if (idToDelete) {
                  setLocalSettings({ ...localSettings, api: { ...localSettings.api, storyboardPresets: (localSettings.api.storyboardPresets || []).filter(p => p.id !== idToDelete) } });
                }
              }}
            >
              Delete
            </button>
          )}
        </div>
        <textarea data-tip={tip.storyboardSystemPrompt}
          className="input textarea"
          value={localSettings.api.storyboard_system_prompt || ''}
          onChange={(e) => setLocalSettings({
            ...localSettings,
            api: { ...localSettings.api, storyboard_system_prompt: e.target.value }
          })}
          placeholder="System prompt for storyboard generation..."
          rows={3}
        />
      </div>

      <div className="form-group">
        <label>{t.settings.enhanceSystemPrompt}</label>
        <div className="flex gap-sm items-start">
          <select data-tip={tip.promptPreset}
            className="input select"
            style={{ minWidth: '160px' }}
            value={localSettings.api.promptPresets?.find(p => p.content === localSettings.api.prompt_system_prompt)?.id || ''}
            onChange={(e) => {
              const presetId = e.target.value;
              if (presetId) {
                const preset = localSettings.api.promptPresets?.find(p => p.id === presetId);
                if (preset) {
                  setLocalSettings({ ...localSettings, api: { ...localSettings.api, prompt_system_prompt: preset.content } });
                }
              }
            }}
          >
            <option value="">— Select preset —</option>
            {(localSettings.api.promptPresets || []).map(p => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
          <button data-tip={tip.promptPresetSave}
            className="btn btn-secondary"
            style={{ flexShrink: 0, padding: '6px 12px' }}
            onClick={() => {
              const name = prompt('Preset name:');
              if (!name || !localSettings.api.prompt_system_prompt.trim()) return;
              const newPreset = { id: Date.now().toString(), name, content: localSettings.api.prompt_system_prompt };
              setLocalSettings({
                ...localSettings,
                api: { ...localSettings.api, promptPresets: [...(localSettings.api.promptPresets || []), newPreset] }
              });
            }}
          >
            Save Current as Preset
          </button>
          {(localSettings.api.promptPresets || []).length > 0 && (
            <button data-tip={tip.promptPresetDelete}
              className="btn btn-ghost"
              style={{ color: '#ef4444', flexShrink: 0 }}
              onClick={() => {
                const idToDelete = localSettings.api.promptPresets?.find(p => p.content === localSettings.api.prompt_system_prompt)?.id;
                if (idToDelete) {
                  setLocalSettings({ ...localSettings, api: { ...localSettings.api, promptPresets: (localSettings.api.promptPresets || []).filter(p => p.id !== idToDelete) } });
                }
              }}
            >
              Delete
            </button>
          )}
        </div>
        <textarea data-tip={tip.promptSystemPrompt}
          className="input textarea"
          value={localSettings.api.prompt_system_prompt || ''}
          onChange={(e) => setLocalSettings({
            ...localSettings,
            api: { ...localSettings.api, prompt_system_prompt: e.target.value }
          })}
          placeholder="System prompt for prompt enhancement..."
          rows={3}
        />
      </div>
    </div>
  );
}
