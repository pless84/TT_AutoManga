import { FiArrowLeft, FiArrowRight } from 'react-icons/fi';
import { useTranslation } from '../../hooks/useTranslation';
import { useWizardTips } from '../../i18n/tips/wizard';
import type { Panel, Project } from '../../types';
import type { StepId, WizardState, LibraryCharacter } from './wizardLogic';

type ProjectSettings = {
  style?: string;
  characters?: { name: string; prompt_block: string }[];
};
export type WizardProject = Project & { settings?: ProjectSettings & Record<string, unknown> };

export type W = ReturnType<typeof useTranslation>['t']['wizard'];
export interface StepProps {
  state: WizardState;
  update: (p: Partial<WizardState>) => void;
  project: WizardProject | null;
  refresh: (id?: string | null) => Promise<WizardProject | null>;
  run: (label: string, fn: () => Promise<void>) => Promise<void>;
  busy: string | null;
  goTo: (s: StepId) => void;
  w: W;
  panels: Panel[];
  pages: NonNullable<WizardProject['composerPages']>;
  library: LibraryCharacter[];
}

export function Nav({ back, next, nextLabel, nextTip, nextDisabled, busy, extra }: {
  back?: () => void; next?: () => void; nextLabel?: string; nextTip?: string; nextDisabled?: boolean;
  busy: string | null; extra?: React.ReactNode;
}) {
  const { t } = useTranslation();
  const tip = useWizardTips();
  return (
    <div className="wizard-nav" data-tour="wizard-nav">
      {back ? (
        <button type="button" className="btn btn-secondary" onClick={back} disabled={!!busy} data-tip={tip.back}>
          <FiArrowLeft size={16} /> {t.wizard.back}
        </button>
      ) : <span />}
      <div className="wizard-nav-right">
        {extra}
        {next && (
          <button type="button" className="btn btn-primary" onClick={next} disabled={!!busy || nextDisabled}
            data-tip={nextTip || tip.next}>
            {busy ? <span className="loading-spinner" /> : null}
            {nextLabel || t.wizard.next} <FiArrowRight size={16} />
          </button>
        )}
      </div>
    </div>
  );
}

export function Tip({ children }: { children: React.ReactNode }) {
  return <div className="wizard-tip" data-tour="wizard-tip">{children}</div>;
}
