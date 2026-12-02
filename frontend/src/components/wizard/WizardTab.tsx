import { FiCheck } from 'react-icons/fi';
import { useProjectStore } from '../../store/projectStore';
import { useTranslation } from '../../hooks/useTranslation';
import { useWizardTips } from '../../i18n/tips/wizard';
import { DEFAULT_STATE, STEPS, maxReachableStep } from './wizardLogic';
import './wizard.css';
import { StoryStep } from './StoryStep';
import { PanelsStep } from './PanelsStep';
import { LookStep } from './LookStep';
import { ArtStep } from './ArtStep';
import { PagesStep } from './PagesStep';
import { FinishStep } from './FinishStep';
import { useWizardData } from './useWizardData';

export function WizardTab() {
  const { t } = useTranslation();
  const w = t.wizard;
  const tip = useWizardTips();
  const { setComposerProjectId, setActiveTab, settings } = useProjectStore();

  const { state, setState, update, project, setProject, error, setError, busy, refresh, library, goTo, run } = useWizardData();

  // a step other than Story needs its project; wait for the first load
  const loading = !!state.projectId && !project && !error && !busy;
  const panels = project?.panels || [];
  const pages = project?.composerPages || [];
  const facts = {
    hasProject: !!project,
    panels: panels.length,
    panelsWithImage: panels.filter(p => p.image).length,
    pages: pages.length,
  };
  const reach = maxReachableStep(facts);
  const stepIndex = STEPS.indexOf(state.step);

  const startOver = () => {
    if (!confirm(w.startOverConfirm)) return;
    setProject(null);
    setError(null);
    setState({ ...DEFAULT_STATE, reading: state.reading, promptFormat: state.promptFormat });
  };

  const stepProps = { state, update, project, refresh, run, busy, goTo, w, panels, pages, library };

  return (
    <div className="wizard">
      <ol className="wizard-steps" aria-label={w.progress} data-tour="wizard-steps">
        {STEPS.map((id, i) => {
          const status = i === stepIndex ? 'current' : i < stepIndex || i <= reach ? 'open' : 'locked';
          return (
            <li key={id} className={`wizard-step is-${status}`}>
              <button
                type="button"
                disabled={status === 'locked' || !!busy}
                onClick={() => goTo(id)}
                data-tip={tip.stepper}
                aria-current={status === 'current' ? 'step' : undefined}
              >
                <span className="wizard-step-num">{i < stepIndex ? <FiCheck size={14} /> : i + 1}</span>
                <span className="wizard-step-label">{w.steps[id].title}</span>
              </button>
            </li>
          );
        })}
      </ol>

      <section className="wizard-card card" data-tour="wizard-card">
        <header className="wizard-card-head">
          <div>
            <h2>{w.steps[state.step].title}</h2>
            <p className="text-secondary">{w.steps[state.step].intro}</p>
          </div>
          {project && (
            <div className="wizard-project" data-tour="wizard-project">
              <span className="badge">{project.name}</span>
              <button type="button" className="btn btn-ghost" onClick={startOver} disabled={!!busy} data-tip={tip.startOver}>
                {w.startOver}
              </button>
            </div>
          )}
        </header>

        {error && <div className="wizard-error" role="alert">{error}</div>}

        {loading ? (
          <div className="wizard-loading"><span className="loading-spinner" /></div>
        ) : <>
        {state.step === 'story' && <StoryStep key={project?.id || 'new'} {...stepProps} />}
        {state.step === 'panels' && <PanelsStep key={project?.id} {...stepProps} />}
        {state.step === 'look' && <LookStep {...stepProps} swarmModel={settings.swarmui.currentModel}
          swarmSteps={settings.swarmui.currentSteps} swarmCfg={settings.swarmui.currentCfgScale} />}
        {state.step === 'art' && <ArtStep {...stepProps} />}
        {state.step === 'pages' && <PagesStep {...stepProps} />}
        {state.step === 'finish' && (
          <FinishStep
            {...stepProps}
            openComposer={() => {
              if (!project) return;
              setComposerProjectId(project.id);
              setActiveTab('composer');
            }}
            startNew={() => { setProject(null); setState({ ...DEFAULT_STATE, reading: state.reading, promptFormat: state.promptFormat }); }}
          />
        )}
        </>}
      </section>

      <p className="wizard-footnote text-muted text-sm">{w.footnote}</p>
    </div>
  );
}
