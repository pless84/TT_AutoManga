import { useEffect, useMemo, useState } from 'react';
import { FiImage } from 'react-icons/fi';
import { fill } from '../../hooks/useTranslation';
import { useWizardTips } from '../../i18n/tips/wizard';
import type { Tips } from '../../i18n/tips';
import { STYLE_PRESETS, castFromPanels, guessPromptFormat, findInLibrary, libraryLook } from './wizardLogic';
import { previewKey, previewPrompt, useStylePreviews, type PreviewState } from './stylePreviews';
import { api } from '../../api/client';
import { thumbUrl } from '../../api/thumbs';
import { Nav, Tip, type StepProps, type W } from './wizardShared';

function StyleCard({ label, style, selected, onSelect, selectTip, keyOf, previews, canDraw, onDraw, w, tip, compact }: {
  label: string; style: string; selected: boolean; onSelect: () => void; selectTip: string;
  keyOf: (s: string) => string; previews: PreviewState; canDraw: boolean;
  onDraw: (s: string) => void; w: W; tip: Tips['wizard']; compact?: boolean;
}) {
  const key = keyOf(style);
  const url = previews.images[key];
  const pending = !!previews.pending[key];
  const error = previews.errors[key];
  return (
    <div className={`wizard-style ${selected ? 'is-on' : ''} ${compact ? 'is-compact' : ''}`}>
      <button type="button" className="wizard-style-pick" onClick={onSelect} aria-pressed={selected} data-tip={selectTip}>
        <span className="wizard-style-img">
          {url
            ? <img src={url} alt="" loading="lazy" onError={() => previews.forget(key)} />
            : <FiImage size={22} />}
          {pending && <span className="wizard-art-overlay"><span className="loading-spinner" /></span>}
        </span>
        <span className="wizard-style-label">{label}</span>
      </button>
      <button type="button" className="btn btn-ghost wizard-style-draw" onClick={() => onDraw(style)}
        disabled={!canDraw || pending} data-tip={error ? `${tip.look.previewFailed} ${error}` : url ? tip.look.redraw : tip.look.preview}>
        {pending ? w.look.previewing : url ? w.look.redraw : w.look.preview}
        {error && !pending ? ' ⚠' : ''}
      </button>
    </div>
  );
}

export function LookStep({ state, update, project, refresh, run, busy, goTo, w, panels, swarmModel, library }: StepProps & { swarmModel: string }) {
  const tip = useWizardTips();
  const cast = useMemo(() => castFromPanels(panels), [panels]);
  const [style, setStyle] = useState(project?.settings?.style || '');
  const [blocks, setBlocks] = useState<Record<string, string>>(() => {
    const out: Record<string, string> = {};
    for (const c of project?.settings?.characters || []) out[c.name] = c.prompt_block;
    return out;
  });
  const guessed = guessPromptFormat(swarmModel || '');

  // art-style previews, drawn with the user's model (see stylePreviews.ts)
  const [swarm, setSwarm] = useState<'checking' | 'ok' | 'down'>('checking');
  useEffect(() => {
    api.get<{ connected: boolean }>('/api/assets/swarmui/test')
      .then(d => setSwarm(d.connected ? 'ok' : 'down'))
      .catch(() => setSwarm('down'));
  }, []);
  const previews = useStylePreviews();
  const keyOf = (s: string) => previewKey(swarmModel, state.promptFormat, s);
  const drawStyles = (styles: string[]) => previews.draw(
    styles.map(s => ({ key: keyOf(s), prompt: previewPrompt(state.promptFormat, s) })),
    { format: state.promptFormat, projectId: project?.id },
  );
  const missing = STYLE_PRESETS.filter(p => !previews.images[keyOf(p.prompt)] && !previews.pending[keyOf(p.prompt)]);
  const previewAll = () => { void drawStyles(missing.map(p => p.prompt)); };
  const previewProps = {
    keyOf, previews, canDraw: swarm === 'ok' && !busy,
    onDraw: (s: string) => { void drawStyles([s]); },
    w, tip,
  };

  const save = () => run('save', async () => {
    if (!project) return;
    const keep = (project.settings?.characters || []).filter(c => !cast.includes(c.name));
    const chars = [
      ...keep,
      ...cast.filter(n => (blocks[n] || '').trim()).map(n => ({ name: n, prompt_block: blocks[n].trim() })),
    ];
    await api.put(`/api/agent/projects/${encodeURIComponent(project.id)}/settings`, {
      json: { style, characters: chars },
    });
    await refresh(state.projectId);
    goTo('art');
  });

  return (
    <div className="wizard-body">
      <div className="wizard-field">
        <span>{w.look.style}</span>
        <div className="wizard-styles">
          {STYLE_PRESETS.map(p => (
            <StyleCard key={p.id} label={w.look.presets[p.id as keyof typeof w.look.presets]}
              style={p.prompt} selected={style === p.prompt} onSelect={() => setStyle(p.prompt)}
              selectTip={tip.look.preset} {...previewProps} />
          ))}
        </div>
        <div className="wizard-preview-bar">
          <button type="button" className="btn btn-secondary" onClick={previewAll}
            disabled={!!busy || swarm !== 'ok' || missing.length === 0} data-tip={tip.look.previewAll}>
            <FiImage size={16} /> {missing.length ? fill(w.look.previewAll, { n: missing.length }) : w.look.previewAllDone}
          </button>
          <span className="text-sm text-muted">
            {swarm === 'down' ? w.look.previewOffline : swarm === 'ok' ? w.look.previewHint : ''}
          </span>
        </div>
        <div className="wizard-custom-style">
          <textarea className="input textarea" rows={2} value={style} placeholder={w.look.stylePlaceholder}
            onChange={e => setStyle(e.target.value)} data-tip={tip.look.style} />
          {style.trim() && !STYLE_PRESETS.some(p => p.prompt === style) && (
            <StyleCard label={w.look.yourStyle} style={style} selected onSelect={() => {}}
              selectTip={tip.look.style} compact {...previewProps} />
          )}
        </div>
      </div>

      <div className="wizard-field">
        <span>{w.look.format}</span>
        <div className="wizard-options">
          {(['danbooru', 'prose'] as const).map(f => (
            <button key={f} type="button" className={`wizard-option ${state.promptFormat === f ? 'is-on' : ''}`}
              onClick={() => update({ promptFormat: f })} data-tip={f === 'prose' ? tip.look.prose : tip.look.tags}>
              <strong>{w.look.formats[f].title}{f === guessed && swarmModel ? ` · ${w.look.suggested}` : ''}</strong>
              <span className="text-secondary text-sm">{w.look.formats[f].desc}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="wizard-field">
        <span>{w.look.cast}</span>
        {cast.length === 0 ? (
          <p className="text-muted text-sm">{w.look.noCast}</p>
        ) : (
          <div className="wizard-cast">
            {cast.map(n => {
              const lib = findInLibrary(n, library);
              const look = lib ? libraryLook(lib) : '';
              return (
                <div key={n} className="wizard-cast-row">
                  <label className="wizard-field">
                    <span className="badge">{lib?.image && <img src={thumbUrl(lib.image, 128)} alt="" loading="lazy" decoding="async" />}{n}</span>
                    <input className="input" value={blocks[n] || ''}
                      placeholder={look ? `${w.look.fromLibrary}: ${look}` : w.look.appearancePlaceholder}
                      onChange={e => setBlocks(b => ({ ...b, [n]: e.target.value }))}
                      data-tip={lib ? fill(tip.look.appearanceLibrary, { name: lib.name }) : tip.look.appearance} />
                  </label>
                  {lib && (
                    <span className="text-sm text-muted wizard-note">
                      {w.look.inLibrary}
                      {lib.lora?.name ? ` · ${w.look.hasLora}` : ''}
                      {lib.image && lib.refWeight ? ` · ${w.look.hasSheet}` : ''}
                      {' · '}{blocks[n]?.trim() ? w.look.overridden : w.look.usingLibrary}
                    </span>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
      <Tip>{w.look.tip}</Tip>
      <Nav busy={busy} back={() => goTo('panels')} next={save} />
    </div>
  );
}
