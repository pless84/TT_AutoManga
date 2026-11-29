import { useState } from 'react';
import { FiLayers } from 'react-icons/fi';
import { fill } from '../../hooks/useTranslation';
import { useWizardTips } from '../../i18n/tips/wizard';
import { prefersVerticalBubbles } from './wizardLogic';
import { api } from '../../api/client';
import { Nav, Tip, type StepProps } from './wizardShared';

export function PagesStep({ state, update, project, refresh, run, busy, goTo, w, pages, panels }: StepProps) {
  const tip = useWizardTips();
  const [stamp, setStamp] = useState(() => Date.now());

  const build = () => run('build', async () => {
    if (!project) return;
    if (pages.length && !confirm(w.pages.rebuildConfirm)) return;
    const base = `/api/agent/projects/${encodeURIComponent(project.id)}`;
    for (const pg of pages) await api.del(`${base}/pages/${encodeURIComponent(pg.id)}`);
    await api.post(`${base}/plan-pages`, {
      json: {
        panels_per_page: state.panelsPerPage, reading: state.reading, dynamic: state.dynamic, apply: true,
        bubbles: { vertical: prefersVerticalBubbles(panels) },
      },
    });
    update({ coverPageId: null });
    await refresh(state.projectId);
    setStamp(Date.now());
  });

  return (
    <div className="wizard-body">
      <div className="wizard-row">
        <div className="wizard-field">
          <span>{w.pages.perPage}</span>
          <div className="wizard-choice">
            {[2, 3, 4, 5, 6].map(n => (
              <button key={n} type="button" className={`wizard-chip ${state.panelsPerPage === n ? 'is-on' : ''}`}
                onClick={() => update({ panelsPerPage: n })} data-tip={tip.pages.perPage}>{n}</button>
            ))}
          </div>
        </div>
        <label className="wizard-toggle">
          <input type="checkbox" checked={state.dynamic} onChange={e => update({ dynamic: e.target.checked })} data-tip={tip.pages.dynamic} />
          <span><strong>{w.pages.dynamic}</strong><br /><span className="text-sm text-secondary">{w.pages.dynamicDesc}</span></span>
        </label>
      </div>
      <button type="button" className="btn btn-primary" onClick={build} disabled={!!busy} data-tip={tip.pages.build}>
        {busy === 'build' ? <span className="loading-spinner" /> : <FiLayers size={16} />}
        {pages.length ? w.pages.rebuild : w.pages.build}
      </button>

      {pages.length > 0 && project && (
        <div className="wizard-pages">
          {[...pages].sort((a, b) => a.order - b.order).map((pg, i) => (
            <a key={pg.id} className="wizard-page" target="_blank" rel="noreferrer"
              href={`/api/agent/projects/${encodeURIComponent(project.id)}/pages/${encodeURIComponent(pg.id)}/preview.png?scale=2&format=jpeg&quality=92`}>
              <img loading="lazy" alt={fill(w.pages.pageN, { n: i + 1 })}
                src={`/api/agent/projects/${encodeURIComponent(project.id)}/pages/${encodeURIComponent(pg.id)}/preview.png?scale=0.6&format=jpeg&v=${stamp}`} />
              <span className="text-sm text-secondary">{fill(w.pages.pageN, { n: i + 1 })}</span>
            </a>
          ))}
        </div>
      )}
      <Tip>{w.pages.tip}</Tip>
      <Nav busy={busy} back={() => goTo('art')} next={() => goTo('finish')} nextDisabled={!pages.length} />
    </div>
  );
}
