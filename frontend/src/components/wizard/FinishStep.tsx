import { useState } from 'react';
import { FiDownload, FiImage, FiLayers, FiPlus } from 'react-icons/fi';
import { useWizardTips } from '../../i18n/tips/wizard';
import { useExportScale } from '../../hooks/useExportScale';
import { api } from '../../api/client';
import { Nav, Tip, type StepProps } from './wizardShared';

export function FinishStep({ state, update, project, refresh, run, busy, goTo, w, panels, pages, openComposer, startNew }:
  StepProps & { openComposer: () => void; startNew: () => void }) {
  const tip = useWizardTips();
  const exportScale = useExportScale();
  const [title, setTitle] = useState(project?.name || '');
  const [subtitle, setSubtitle] = useState('');
  const [numbers, setNumbers] = useState(true);
  const [links, setLinks] = useState<{ pdf?: string; zip?: string }>({});
  const hasCover = !!state.coverPageId && pages.some(p => p.id === state.coverPageId);

  const addCover = () => run('cover', async () => {
    if (!project) return;
    const art = panels.find(p => p.image);
    if (!art) return;
    const base = `/api/agent/projects/${encodeURIComponent(project.id)}`;
    if (hasCover) await api.del(`${base}/pages/${encodeURIComponent(state.coverPageId!)}`);
    const res = await api.post<{ page: { id: string } }>(`${base}/cover`, {
      json: { title: title.trim(), subtitle: subtitle.trim() || undefined, panel_id: art.id },
    });
    update({ coverPageId: res.page.id });
    await refresh(state.projectId);
  });

  const exportAs = (format: 'pdf' | 'zip') => run(format, async () => {
    if (!project) return;
    const res = await api.post<{ pdf?: { url: string }; zip?: { url: string } }>('/api/agent/export', {
      json: { project_id: project.id, format, scale: exportScale, page_numbers: numbers },
    });
    const url = res[format]?.url;
    if (url) {
      setLinks(l => ({ ...l, [format]: url }));
      window.open(url, '_blank', 'noopener');
    }
  });

  return (
    <div className="wizard-body">
      <div className="wizard-row">
        <label className="wizard-field">
          <span>{w.finish.coverTitle}</span>
          <input className="input" value={title} onChange={e => setTitle(e.target.value)} data-tip={tip.finish.coverTitle} />
        </label>
        <label className="wizard-field">
          <span>{w.finish.coverSubtitle}</span>
          <input className="input" value={subtitle} placeholder={w.finish.optional} onChange={e => setSubtitle(e.target.value)} data-tip={tip.finish.subtitle} />
        </label>
      </div>
      <button type="button" className="btn btn-secondary" onClick={addCover} disabled={!!busy || !title.trim()} data-tip={tip.finish.cover}>
        {busy === 'cover' ? <span className="loading-spinner" /> : <FiImage size={16} />}
        {hasCover ? w.finish.replaceCover : w.finish.addCover}
      </button>

      <hr className="wizard-sep" />

      <label className="wizard-toggle">
        <input type="checkbox" checked={numbers} onChange={e => setNumbers(e.target.checked)} data-tip={tip.finish.pageNumbers} />
        <span>{w.finish.pageNumbers}</span>
      </label>
      <div className="wizard-choice">
        {(['pdf', 'zip'] as const).map(f => (
          <button key={f} type="button" className="btn btn-primary" onClick={() => exportAs(f)} disabled={!!busy} data-tip={f === 'pdf' ? tip.finish.pdf : tip.finish.zip}>
            {busy === f ? <span className="loading-spinner" /> : <FiDownload size={16} />}
            {f === 'pdf' ? w.finish.pdf : w.finish.zip}
          </button>
        ))}
      </div>
      {(links.pdf || links.zip) && (
        <p className="text-sm">
          {w.finish.ready}{' '}
          {links.pdf && <a href={links.pdf} target="_blank" rel="noreferrer">PDF</a>}
          {links.pdf && links.zip && ' · '}
          {links.zip && <a href={links.zip} target="_blank" rel="noreferrer">ZIP</a>}
        </p>
      )}

      <Tip>{w.finish.tip}</Tip>
      <Nav busy={busy} back={() => goTo('pages')}
        extra={<>
          <button type="button" className="btn btn-secondary" onClick={openComposer} disabled={!!busy} data-tip={tip.finish.composer}>
            <FiLayers size={16} /> {w.finish.composer}
          </button>
          <button type="button" className="btn btn-secondary" onClick={startNew} disabled={!!busy} data-tip={tip.finish.newComic}>
            <FiPlus size={16} /> {w.finish.newComic}
          </button>
        </>} />
    </div>
  );
}
