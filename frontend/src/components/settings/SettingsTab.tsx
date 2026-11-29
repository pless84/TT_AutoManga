import { FiSave, FiRefreshCw, FiCheck } from 'react-icons/fi';
import { useSettingsTips } from '../../i18n/tips/settings';
import { IpAdapterSection, TrainingSection } from './ReferenceTrainingSettings';
import { ApiSection } from './ApiSection';
import { SwarmUISection } from './SwarmUISection';
import { DefaultsSection } from './DefaultsSection';
import { ContentRatingSection } from './ContentRatingSection';
import { AccessSection } from './AccessSection';
import { useSettingsData } from './useSettingsData';

export function SettingsTab() {
  const tip = useSettingsTips();
  const {
    localSettings, setLocalSettings, isSaving, saveSuccess, saveError,
    ipadapter, setIpadapter, training, setTraining, defaultRating, setDefaultRating,
    isTestingSwarmUI, swarmUIStatus, testSwarmUIConnection, handleSave, handleReset,
  } = useSettingsData();

  return (
    <div className="settings-tab">
      <div className="settings-header flex items-center justify-between mb-lg">
        <div>
          <h3>Settings</h3>
          <p className="text-sm text-secondary mt-sm">
            Configure API endpoints and application preferences
          </p>
        </div>
        <div className="flex gap-sm">
          <button data-tip={tip.reset} className="btn btn-secondary" onClick={handleReset}>
            <FiRefreshCw size={14} /> Reset to Defaults
          </button>
          <button data-tip={tip.save} className="btn btn-primary" onClick={handleSave} disabled={isSaving} data-tour="settings-save">
            {saveSuccess ? <FiCheck size={14} /> : <FiSave size={14} />}
            {saveSuccess ? 'Saved!' : 'Save Settings'}
          </button>
        </div>
      </div>
      {saveError && <p className="settings-save-error mb-md" role="alert">{saveError}</p>}

      <div className="settings-sections">
        <ApiSection localSettings={localSettings} setLocalSettings={setLocalSettings} />

        <SwarmUISection localSettings={localSettings} setLocalSettings={setLocalSettings}
          isTestingSwarmUI={isTestingSwarmUI} swarmUIStatus={swarmUIStatus} testSwarmUIConnection={testSwarmUIConnection} />

        <IpAdapterSection value={ipadapter} onChange={setIpadapter} />

        {training && <TrainingSection value={training} onChange={setTraining} />}

        <DefaultsSection localSettings={localSettings} setLocalSettings={setLocalSettings} />

        {defaultRating && <ContentRatingSection defaultRating={defaultRating} setDefaultRating={setDefaultRating} />}

        <AccessSection />
      </div>

      <style>{`
        .settings-sections {
          display: flex;
          flex-direction: column;
          gap: var(--space-lg);
          max-width: 800px;
        }
        .settings-section {
          padding: var(--space-lg);
        }
        .settings-save-error {
          color: var(--error, #ef4444);
          font-size: 13px;
        }
        .settings-section h4 {
          font-size: 16px;
          font-weight: 600;
          margin-bottom: var(--space-xs);
        }
        .form-group {
          margin-bottom: var(--space-md);
        }
        .form-group label {
          display: block;
          font-size: 13px;
          font-weight: 500;
          color: var(--text-secondary);
          margin-bottom: var(--space-xs);
        }
        .form-group .input {
          width: 100%;
        }
        .form-row {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
          gap: var(--space-md);
        }
        .input-with-icon {
          position: relative;
        }
        .input-with-icon .input {
          padding-right: 40px;
        }
        .input-with-icon .icon-btn {
          position: absolute;
          right: 8px;
          top: 50%;
          transform: translateY(-50%);
          background: none;
          border: none;
          cursor: pointer;
          color: var(--text-muted);
          padding: var(--space-xs);
        }
        .input-with-icon .icon-btn:hover {
          color: var(--text-primary);
        }
        .range-labels {
          display: flex;
          justify-content: space-between;
          font-size: 11px;
          color: var(--text-muted);
          margin-top: var(--space-xs);
        }
        .slider {
          width: 100%;
        }
        .toggle-switch {
          position: relative;
          display: inline-block;
          width: 48px;
          height: 24px;
        }
        .toggle-switch input {
          opacity: 0;
          width: 0;
          height: 0;
        }
        .toggle-slider {
          position: absolute;
          cursor: pointer;
          top: 0;
          left: 0;
          right: 0;
          bottom: 0;
          background-color: var(--border-default);
          transition: 0.3s;
          border-radius: 24px;
        }
        .toggle-slider:before {
          position: absolute;
          content: "";
          height: 18px;
          width: 18px;
          left: 3px;
          bottom: 3px;
          background-color: white;
          transition: 0.3s;
          border-radius: 50%;
        }
        .toggle-switch input:checked + .toggle-slider {
          background-color: var(--accent-primary);
        }
        .toggle-switch input:checked + .toggle-slider:before {
          transform: translateX(24px);
        }
      `}</style>
    </div>
  );
}
