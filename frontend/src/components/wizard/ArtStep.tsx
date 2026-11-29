import { useEffect, useRef, useState } from 'react';
import { FiImage, FiRefreshCw, FiZap } from 'react-icons/fi';
import { fill } from '../../hooks/useTranslation';
import { useWizardTips } from '../../i18n/tips/wizard';
import { usePoll } from '../../hooks/usePoll';
import type { Panel } from '../../types';
import { promptForPanel, isComicsConversion } from './wizardLogic';
import { api } from '../../api/client';
import { thumbUrl } from '../../api/thumbs';
import { Nav, Tip, type StepProps } from './wizardShared';

type JobSnap = { status: string; total: number; done: number; items: { panel_id: string; status: string; error?: string }[] };

export function ArtStep({ state, project, refresh, run, busy, goTo, w, panels }: StepProps) {
  const tip = useWizardTips();
  const [swarm, setSwarm] = useState<'checking' | 'ok' | 'down'>('checking');
  const [job, setJob] = useState<JobSnap | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  // the job's done count when the project was last reloaded
  const refreshedAt = useRef(-1);

  useEffect(() => {
    api.get<{ connected: boolean }>('/api/assets/swarmui/test')
      .then(d => setSwarm(d.connected ? 'ok' : 'down'))
      .catch(() => setSwarm('down'));
  }, []);

  // follow the batch job every 2.5 s (from its start) until it is done;
  // reload the project only when another panel finished, not every poll
  usePoll(async (signal) => {
    try {
      const snap = await api.get<JobSnap>(`/api/agent/jobs/${jobId}`);
      if (signal.aborted) return;
      setJob(snap);
      if (snap.done !== refreshedAt.current) {
        refreshedAt.current = snap.done;
        await refresh(state.projectId);
      }
      if (snap.status === 'done') setJobId(null);
    } catch {
      if (!signal.aborted) setJobId(null);   // server restarted: the job table is gone
    }
  }, 2500, { enabled: !!jobId, immediate: true });

  const generate = (targets: Panel[]) => run('gen', async () => {
    if (!project || !targets.length) return;
    const res = await api.post<{ job_id: string }>('/api/agent/generate-batch', {
      json: {
        project_id: project.id,
        concurrency: 1,
        jobs: targets.map(p => ({
          panel_id: p.id,
          prompt: promptForPanel(p, state.promptFormat),
          negative_prompt: p.prompt?.negativePrompt || '',
          seed: p.prompt?.seed,
          prompt_format: state.promptFormat,
          inject_characters: !isComicsConversion(project),
        })),
      },
    });
    setJob(null);
    refreshedAt.current = -1;
    setJobId(res.job_id);
  });

  const statusOf = (id: string) => job?.items.find(i => i.panel_id === id);
  const missing = panels.filter(p => !p.image);
  const running = !!jobId;
  const withArt = panels.length - missing.length;

  return (
    <div className="wizard-body">
      <div className={`wizard-status is-${swarm}`}>
        {swarm === 'checking' ? w.art.checking : swarm === 'ok' ? w.art.connected : w.art.disconnected}
      </div>

      <div className="wizard-art-bar">
        <button type="button" className="btn btn-primary" disabled={!!busy || running || swarm === 'down' || !missing.length}
          onClick={() => generate(missing)} data-tip={tip.art.generate}>
          {running ? <span className="loading-spinner" /> : <FiZap size={16} />}
          {missing.length ? fill(w.art.generateMissing, { n: missing.length }) : w.art.allDone}
        </button>
        {job && (
          <div className="wizard-progress" aria-live="polite">
            <div className="wizard-progress-bar"><div style={{ width: `${(job.done / Math.max(1, job.total)) * 100}%` }} /></div>
            <span className="text-sm text-secondary">{fill(w.art.progress, { done: job.done, total: job.total })}</span>
          </div>
        )}
      </div>

      <div className="wizard-art-grid">
        {panels.map((p, i) => {
          const st = statusOf(p.id);
          const working = running && st && (st.status === 'queued' || st.status === 'running' || st.status === 'pending');
          return (
            <figure key={p.id} className="wizard-art">
              <div className="wizard-art-img">
                {p.image ? <img src={thumbUrl(p.image, 512)} alt={p.scene} loading="lazy" decoding="async" /> : <FiImage size={28} />}
                {working && <div className="wizard-art-overlay"><span className="loading-spinner" /></div>}
              </div>
              <figcaption>
                <span className="badge">{i + 1}</span>
                <span className="wizard-art-scene" title={p.scene}>{p.scene}</span>
                <button type="button" className="btn btn-ghost" data-tip={tip.art.redo} aria-label={w.art.redo}
                  disabled={!!busy || running || swarm === 'down'} onClick={() => generate([p])}>
                  <FiRefreshCw size={14} />
                </button>
              </figcaption>
              {st?.error && <p className="wizard-art-error text-sm">{st.error}</p>}
            </figure>
          );
        })}
      </div>
      <Tip>{w.art.tip}</Tip>
      <Nav busy={busy} back={() => goTo('look')} next={() => goTo('pages')}
        nextDisabled={running || withArt === 0}
        nextLabel={missing.length && withArt ? fill(w.art.continueWith, { n: withArt }) : undefined} />
    </div>
  );
}
