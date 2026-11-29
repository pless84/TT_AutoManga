import { FiCheck, FiX } from 'react-icons/fi';
import { useTranslation } from '../../hooks/useTranslation';
import { useSettingsTips } from '../../i18n/tips/settings';
import type { SettingsSectionProps, SwarmUITestProps } from './useSettingsData';

/** Settings → SwarmUI: address and connection test, presets, model, LoRAs, sampling. */
export function SwarmUISection({
  localSettings, setLocalSettings, isTestingSwarmUI, swarmUIStatus, testSwarmUIConnection,
}: SettingsSectionProps & SwarmUITestProps) {
  const { t } = useTranslation();
  const tip = useSettingsTips();

  return (
    <div className="settings-section card" data-tour="settings-swarmui">
      <h4>{t.settings.swarmui}</h4>
      <p className="text-sm text-secondary mb-md">
        {t.settings.swarmuiDesc}
      </p>

      <div className="form-group">
        <label>{t.settings.address}</label>
        <div className="flex gap-sm">
          <input data-tip={tip.swarmAddress}
            className="input"
            type="text"
            value={localSettings.swarmui.address}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              swarmui: { ...localSettings.swarmui, address: e.target.value }
            })}
            placeholder="http://127.0.0.1:7801"
          />
          <button data-tip={tip.swarmTest} 
            className="btn btn-secondary"
            onClick={testSwarmUIConnection}
            disabled={isTestingSwarmUI}
          >
            {isTestingSwarmUI ? (
              <span className="loading-spinner" />
            ) : swarmUIStatus === true ? (
              <><FiCheck size={14} /> {t.settings.connected || 'Connected'}</>
            ) : swarmUIStatus === false ? (
              <><FiX size={14} /> {t.settings.failed || 'Failed'}</>
            ) : (
              t.settings.testConnection
            )}
          </button>
        </div>
      </div>

      <div className="form-group">
        <label>Preset</label>
        <div className="flex gap-sm items-center">
          <select data-tip={tip.swarmPreset}
            className="input select"
            style={{ minWidth: '200px' }}
            value={localSettings.swarmui.activePresetId}
            onChange={(e) => {
              const presetId = e.target.value;
              if (presetId === '__custom__') {
                setLocalSettings({
                  ...localSettings,
                  swarmui: { ...localSettings.swarmui, activePresetId: '' }
                });
              } else {
                const preset = localSettings.swarmui.presets.find(p => p.id === presetId);
                if (preset) {
                  setLocalSettings({
                    ...localSettings,
                    swarmui: {
                      ...localSettings.swarmui,
                      activePresetId: presetId,
                      currentModel: preset.model,
                      currentLoras: preset.loras,
                      currentSteps: preset.steps,
                      currentCfgScale: preset.cfgScale,
                      currentWidth: preset.width,
                      currentHeight: preset.height,
                      currentSamplerName: preset.samplerName,
                      promptSuffix: preset.promptSuffix ?? '',
                    }
                  });
                }
              }
            }}
          >
            <option value="">Custom (no preset)</option>
            {(localSettings.swarmui.presets || []).map(preset => (
              <option key={preset.id} value={preset.id}>{preset.name}</option>
            ))}
          </select>
          <button data-tip={tip.swarmPresetSave}
            className="btn btn-secondary"
            onClick={() => {
              const name = prompt('Preset name:');
              if (!name) return;
              const newPreset = {
                id: Date.now().toString(),
                name,
                model: localSettings.swarmui.currentModel,
                loras: localSettings.swarmui.currentLoras,
                steps: localSettings.swarmui.currentSteps,
                cfgScale: localSettings.swarmui.currentCfgScale,
                width: localSettings.swarmui.currentWidth,
                height: localSettings.swarmui.currentHeight,
                samplerName: localSettings.swarmui.currentSamplerName,
                promptSuffix: localSettings.swarmui.promptSuffix,
              };
              setLocalSettings({
                ...localSettings,
                swarmui: {
                  ...localSettings.swarmui,
                  presets: [...(localSettings.swarmui.presets || []), newPreset],
                  activePresetId: newPreset.id,
                }
              });
            }}
          >
            Save Current as Preset
          </button>
          {localSettings.swarmui.activePresetId && (
            <button data-tip={tip.swarmPresetDelete}
              className="btn btn-ghost"
              onClick={() => {
                setLocalSettings({
                  ...localSettings,
                  swarmui: {
                    ...localSettings.swarmui,
                    presets: (localSettings.swarmui.presets || []).filter(p => p.id !== localSettings.swarmui.activePresetId),
                    activePresetId: '',
                  }
                });
              }}
            >
              <FiX size={14} /> Delete
            </button>
          )}
        </div>
      </div>

      <div className="form-row">
        <div className="form-group">
          <label>Model (SD Model)</label>
          <input data-tip={tip.swarmModel}
            className="input"
            type="text"
            value={localSettings.swarmui.currentModel}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              swarmui: { ...localSettings.swarmui, currentModel: e.target.value, activePresetId: '' }
            })}
            placeholder="e.g., amanatsuIllustrious_v2"
          />
        </div>
        <div className="form-group">
          <label>Sampler</label>
          <select data-tip={tip.sampler}
            className="input select"
            value={localSettings.swarmui.currentSamplerName}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              swarmui: { ...localSettings.swarmui, currentSamplerName: e.target.value, activePresetId: '' }
            })}
          >
            <option value="Euler">Euler</option>
            <option value="Euler a">Euler a</option>
            <option value="DPM++ 2M">DPM++ 2M</option>
            <option value="DPM++ SDE">DPM++ SDE</option>
            <option value="DDIM">DDIM</option>
            <option value="UniPC">UniPC</option>
          </select>
        </div>
      </div>

      <div className="form-row">
        <div className="form-group">
          <label>Steps</label>
          <input data-tip={tip.steps}
            className="input"
            type="number"
            min={1}
            max={100}
            value={localSettings.swarmui.currentSteps}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              swarmui: { ...localSettings.swarmui, currentSteps: parseInt(e.target.value) || 20, activePresetId: '' }
            })}
          />
        </div>
        <div className="form-group">
          <label>CFG Scale</label>
          <input data-tip={tip.cfg}
            className="input"
            type="number"
            min={1}
            max={30}
            step={0.5}
            value={localSettings.swarmui.currentCfgScale}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              swarmui: { ...localSettings.swarmui, currentCfgScale: parseFloat(e.target.value) || 7, activePresetId: '' }
            })}
          />
        </div>
      </div>

      <div className="form-group">
        <label>Aspect Ratio</label>
        <div className="flex gap-sm flex-wrap">
          {[
            { label: '1:1 (512)', w: 512, h: 512 },
            { label: '1:1 (1024)', w: 1024, h: 1024 },
            { label: '3:4 (768x1024)', w: 768, h: 1024 },
            { label: '5:8 (768x1216)', w: 768, h: 1216 },
            { label: '9:16 (768x1344)', w: 768, h: 1344 },
            { label: '9:16 (1024)', w: 1024, h: 1820 },
            { label: '2:3 (512x768)', w: 512, h: 768 },
            { label: '16:9 (1920x1080)', w: 1920, h: 1080 },
          ].map(ratio => (
            <button data-tip={tip.aspect}
              key={ratio.label}
              className={`btn btn-sm ${localSettings.swarmui.currentWidth === ratio.w && localSettings.swarmui.currentHeight === ratio.h ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setLocalSettings({
                ...localSettings,
                swarmui: { ...localSettings.swarmui, currentWidth: ratio.w, currentHeight: ratio.h, activePresetId: '' }
              })}
            >
              {ratio.label}
            </button>
          ))}
        </div>
      </div>

      <div className="form-group">
        <label>LoRA Models</label>
        <div className="lora-list">
          {(localSettings.swarmui.currentLoras || []).map((lora, idx) => (
            <div key={idx} className="lora-item flex items-center gap-sm mb-sm">
              <input data-tip={tip.loraName}
                className="input"
                type="text"
                value={lora.name}
                onChange={(e) => {
                  const newLoras = [...(localSettings.swarmui.currentLoras || [])];
                  newLoras[idx] = { ...newLoras[idx], name: e.target.value };
                  setLocalSettings({
                    ...localSettings,
                    swarmui: { ...localSettings.swarmui, currentLoras: newLoras, activePresetId: '' }
                  });
                }}
                placeholder="lora_name.safetensors"
              />
              <input data-tip={tip.loraWeight}
                className="input"
                type="number"
                min={-2}
                max={2}
                step={0.1}
                value={lora.weight}
                onChange={(e) => {
                  const newLoras = [...(localSettings.swarmui.currentLoras || [])];
                  newLoras[idx] = { ...newLoras[idx], weight: parseFloat(e.target.value) || 1 };
                  setLocalSettings({
                    ...localSettings,
                    swarmui: { ...localSettings.swarmui, currentLoras: newLoras, activePresetId: '' }
                  });
                }}
                style={{ width: '80px' }}
              />
              <button data-tip={tip.loraRemove} aria-label={tip.loraRemove}
                className="btn btn-ghost"
                onClick={() => {
                  const newLoras = (localSettings.swarmui.currentLoras || []).filter((_, i) => i !== idx);
                  setLocalSettings({
                    ...localSettings,
                    swarmui: { ...localSettings.swarmui, currentLoras: newLoras, activePresetId: '' }
                  });
                }}
              >
                <FiX size={14} />
              </button>
            </div>
          ))}
          <button data-tip={tip.loraAdd}
            className="btn btn-secondary"
            onClick={() => {
              setLocalSettings({
                ...localSettings,
                swarmui: {
                  ...localSettings.swarmui,
                  currentLoras: [...(localSettings.swarmui.currentLoras || []), { name: '', weight: 1 }],
                  activePresetId: ''
                }
              });
            }}
          >
            + Add LoRA
          </button>
        </div>
        <span className="text-xs text-muted">Format: lora_name.safetensors, weight typically -2 to 2</span>
      </div>

      <div className="form-group mt-md">
        <label>Prompt Suffix</label>
        <textarea data-tip={tip.promptSuffix}
          className="input textarea"
          rows={3}
          value={localSettings.swarmui.promptSuffix}
          onChange={(e) => setLocalSettings({
            ...localSettings,
            swarmui: { ...localSettings.swarmui, promptSuffix: e.target.value, activePresetId: '' }
          })}
          placeholder="score_9, score_8_up, <lora:Anime_in_real:0.17>..."
        />
        <span className="text-xs text-muted">
          {t.settings.promptSuffixHint || 'Automatically appended to all generation prompts. Good for quality tags, LoRA activations, and style keywords.'}
        </span>
      </div>
    </div>
  );
}
