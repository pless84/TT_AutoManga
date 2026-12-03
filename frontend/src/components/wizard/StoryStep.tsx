import { useEffect, useState } from 'react';
import { FiUpload, FiUser, FiEdit3, FiFileText } from 'react-icons/fi';
import { fill, useTranslation } from '../../hooks/useTranslation';
import { useWizardTips } from '../../i18n/tips/wizard';
import { useStoryImport } from '../storyboard/useStoryImport';
import { castNote } from './wizardLogic';
import { hasWriterPrompt, WriterPrompt } from '../writerPrompt/WriterPrompt';
import { CastSwap } from './CastSwap';
import { api } from '../../api/client';
import { thumbUrl } from '../../api/thumbs';
import { Nav, Tip, type StepProps, type WizardProject } from './wizardShared';

export function StoryStep({ state, update, project, refresh, run, busy, goTo, w, library }: StepProps) {
  const tip = useWizardTips();
  const { t } = useTranslation();
  const [name, setName] = useState(project?.name || '');
  const [existing, setExisting] = useState<{ id: string; name: string; stats: { panels: number } }[]>([]);
  useEffect(() => {
    if (project) return;
    api.get<{ projects: typeof existing }>('/api/agent/projects')
      .then(d => setExisting(d.projects || []))
      .catch(() => setExisting([]));
  }, [project]);

  const ensureProject = async (): Promise<string> => {
    if (state.projectId && project) {
      if (name.trim() && name.trim() !== project.name) {
        await api.post('/api/projects/save', { json: { ...project, name: name.trim() } });
      }
      return state.projectId;
    }
    const data = await api.post<{ project: WizardProject }>('/api/agent/projects', {
      json: { name: name.trim() || w.story.untitled },
    });
    update({ projectId: data.project.id, coverPageId: null });
    await refresh(data.project.id);
    return data.project.id;
  };

  const withAI = () => run('ai', async () => {
    if (project?.panels.length && !confirm(w.story.replaceConfirm)) return;
    const id = await ensureProject();
    await api.post('/api/agent/storyboard', {
      json: { project_id: id, text: state.storyText + castNote(state.cast, library), detail_level: state.detailLevel, replace: true },
    }).catch((e: Error) => {
      // the endpoint/key hint only helps when the model could not be reached;
      // a reply it could not read already says what to do
      throw new Error(/invalid JSON/.test(e.message) ? e.message : `${e.message} — ${w.story.llmHint}`);
    });
    await refresh(id);
    goTo('panels');
  });

  const manually = () => run('manual', async () => {
    const id = await ensureProject();
    await refresh(id);
    goTo('panels');
  });

  const resume = (id: string) => run('resume', async () => {
    update({ projectId: id, coverPageId: null });
    const p = await refresh(id);
    if (p) goTo('panels');
  });

  const [showPrompt, setShowPrompt] = useState(false);

  const count = ['~1-2', '~3-4', '~5-6', '~7-8', '~10+'][state.detailLevel - 1];
  const storyImport = useStoryImport(state.storyText, text => update({ storyText: text }));

  return (
    <div className="wizard-body">
      <label className="wizard-field">
        <span>{w.story.name}</span>
        <input className="input" value={name} onChange={e => setName(e.target.value)}
          placeholder={w.story.namePlaceholder} maxLength={120} data-tip={tip.story.name} />
      </label>

      <div className="wizard-field">
        <div className="wizard-field-head">
          <label htmlFor="wizard-story-text">{w.story.text}</label>
          {storyImport.fileInput}
          {hasWriterPrompt && (
            <button type="button" className={`btn btn-ghost wizard-head-push${showPrompt ? ' is-on' : ''}`}
              aria-expanded={showPrompt} onClick={() => setShowPrompt(v => !v)} data-tip={tip.story.writerPrompt}>
              <FiFileText size={14} /> {t.writerPrompt.title}
            </button>
          )}
          <button type="button" className="btn btn-ghost" onClick={storyImport.open} disabled={!!busy}
            data-tip={tip.story.importFile}>
            <FiUpload size={14} /> {w.story.importFile}
          </button>
        </div>
        <textarea id="wizard-story-text" className={`input textarea wizard-story${storyImport.dragOver ? ' is-drop' : ''}`}
          rows={9} value={state.storyText}
          onChange={e => update({ storyText: e.target.value })}
          {...storyImport.dropProps}
          placeholder={w.story.textPlaceholder} data-tip={tip.story.text} />
        {showPrompt && hasWriterPrompt && <WriterPrompt hint={w.story.writerPromptHint} copyTip={tip.story.copyPrompt} />}
      </div>

      {library.length > 0 && (
        <div className="wizard-field">
          <span>{w.story.cast} <em className="text-muted">({w.story.optional})</em></span>
          <div className="wizard-choice">
            {library.map(c => {
              const on = state.cast.some(n => n.toLowerCase() === c.name.trim().toLowerCase());
              return (
                <button key={c.id || c.name} type="button" className={`wizard-chip wizard-person ${on ? 'is-on' : ''}`}
                  aria-pressed={on}
                  data-tip={fill(on ? tip.story.castRemove : tip.story.castAdd, { name: c.name })}
                  onClick={() => update({ cast: on
                    ? state.cast.filter(n => n.toLowerCase() !== c.name.trim().toLowerCase())
                    : [...state.cast, c.name.trim()] })}>
                  {c.image ? <img src={thumbUrl(c.image, 128)} alt="" loading="lazy" decoding="async" /> : <FiUser size={14} />}
                  {c.name}
                </button>
              );
            })}
          </div>
          <span className="text-sm text-muted wizard-note">{w.story.castHint}</span>
        </div>
      )}

      {library.length > 0 && state.storyText.trim() && (
        <CastSwap storyText={state.storyText} cast={state.cast} library={library} disabled={!!busy}
          onApply={(storyText, cast) => update({ storyText, cast })} />
      )}

      <div className="wizard-row">
        <label className="wizard-field">
          <span>{w.story.length} <em className="text-muted">({fill(w.story.panelCount, { n: count })})</em></span>
          <input type="range" className="slider" min={1} max={5} value={state.detailLevel}
            onChange={e => update({ detailLevel: Number(e.target.value) })} data-tip={tip.story.length} />
          <div className="wizard-range-labels text-muted"><span>{w.story.short}</span><span>{w.story.long}</span></div>
        </label>
        <div className="wizard-field">
          <span>{w.story.reading}</span>
          <div className="wizard-choice">
            {(['rtl', 'ltr'] as const).map(r => (
              <button key={r} type="button" className={`wizard-chip ${state.reading === r ? 'is-on' : ''}`}
                onClick={() => update({ reading: r })} data-tip={r === 'rtl' ? tip.story.rtl : tip.story.ltr}>
                {r === 'rtl' ? w.story.rtl : w.story.ltr}
              </button>
            ))}
          </div>
        </div>
      </div>

      <Tip>{w.story.tip}</Tip>

      <Nav
        busy={busy}
        next={withAI}
        nextLabel={busy === 'ai' ? w.story.writing : w.story.withAI}
        nextTip={tip.story.withAI}
        nextDisabled={!state.storyText.trim()}
        extra={
          <button type="button" className="btn btn-secondary" onClick={manually} disabled={!!busy} data-tip={tip.story.manual}>
            <FiEdit3 size={16} /> {project?.panels.length ? w.story.keepPanels : w.story.manual}
          </button>
        }
      />

      {!project && existing.length > 0 && (
        <details className="wizard-resume">
          <summary>{w.story.continueExisting}</summary>
          <ul>
            {existing.slice(0, 30).map(p => (
              <li key={p.id}>
                <button type="button" className="btn btn-ghost" onClick={() => resume(p.id)} disabled={!!busy} data-tip={tip.story.resume}>
                  {p.name || p.id} <span className="text-muted">· {fill(w.story.panelsN, { n: p.stats?.panels ?? 0 })}</span>
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
