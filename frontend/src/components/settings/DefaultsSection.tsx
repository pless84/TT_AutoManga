import { useSettingsTips } from '../../i18n/tips/settings';
import type { SettingsSectionProps } from './useSettingsData';

/** Settings → Default settings: language, detail level, auto-save. */
export function DefaultsSection({ localSettings, setLocalSettings }: SettingsSectionProps) {
  const tip = useSettingsTips();

  return (
    <div className="settings-section card" data-tour="settings-defaults">
      <h4>Default Settings</h4>
      <p className="text-sm text-secondary mb-md">
        Configure default values for new projects
      </p>

      <div className="form-row">
        <div className="form-group">
          <label>Language / 语言</label>
          <select data-tip={tip.language}
            className="input select"
            value={localSettings.language}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              language: e.target.value
            })}
          >
            <option value="en">English</option>
            <option value="zh">中文</option>
          </select>
        </div>

        <div className="form-group">
          <label>Default Detail Level</label>
          <input data-tip={tip.detailLevel}
            className="input"
            type="number"
            min={1}
            max={5}
            value={localSettings.defaults.detailLevel}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              defaults: { ...localSettings.defaults, detailLevel: parseInt(e.target.value) }
            })}
          />
          <input data-tip={tip.detailLevel} 
            type="range" 
            className="slider mt-sm"
            min={1}
            max={5}
            value={localSettings.defaults.detailLevel}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              defaults: { ...localSettings.defaults, detailLevel: parseInt(e.target.value) }
            })}
          />
          <div className="range-labels">
            <span>Abstract</span>
            <span>Detailed</span>
          </div>
        </div>

        <div className="form-group">
          <label>Export Quality</label>
          <select data-tip={tip.exportQuality}
            className="input select"
            value={localSettings.defaults.exportQuality}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              defaults: { ...localSettings.defaults, exportQuality: e.target.value }
            })}
          >
            <option value="standard">Standard (600×900 px pages)</option>
            <option value="high">High (1200×1800 px)</option>
            <option value="print">Print (2400×3600 px)</option>
          </select>
        </div>

        <div className="form-group">
          <label>Save at least every (seconds)</label>
          <input data-tip={tip.autoSave}
            className="input"
            type="number"
            min={30}
            max={600}
            step={30}
            value={localSettings.defaults.autoSaveInterval}
            onChange={(e) => setLocalSettings({
              ...localSettings,
              defaults: { ...localSettings.defaults, autoSaveInterval: parseInt(e.target.value) }
            })}
          />
        </div>
      </div>
    </div>
  );
}
