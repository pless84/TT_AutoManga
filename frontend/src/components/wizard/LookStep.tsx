import { useEffect, useMemo, useState } from 'react';
import { FiImage, FiUser } from 'react-icons/fi';
import { fill } from '../../hooks/useTranslation';
import { useWizardTips } from '../../i18n/tips/wizard';
import type { Tips } from '../../i18n/tips';
import { STYLE_PRESETS, castFromPanels, guessPromptFormat, findInLibrary, libraryLook, modelLabel, type PromptFormat } from './wizardLogic';
import { characterPrompt, previewKey, previewPrompt, useStylePreviews, type PreviewState } from './stylePreviews';
import { api } from '../../api/client';
import { thumbUrl } from '../../api/thumbs';
import { Nav, Tip, type StepProps, type W } from './wizardShared';

/** How a style is previewed: its model, prompt format and own steps/CFG. */
interface Look { style: string; model: string; format: PromptFormat; steps?: number; cfgScale?: number }

function StyleCard({ label, look, selected, onSelect, selectTip, keyOf, previews, canDraw, onDraw, w, tip, compact }: {
  label: string; look: Look; selected: boolean; onSelect: () => void; selectTip: string;
  keyOf: (l: Look) => string; previews: PreviewState; canDraw: boolean;
  onDraw: (l: Look) => void; w: W; tip: Tips['wizard']; compact?: boolean;
}) {
  const key = keyOf(look);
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
      <button type="button" className="btn btn-ghost wizard-style-draw" onClick={() => onDraw(look)}
        disabled={!canDraw || pending} data-tip={error ? `${tip.look.previewFailed} ${error}` : url ? tip.look.redraw : tip.look.preview}>
        {pending ? w.look.previewing : url ? w.look.redraw : w.look.preview}
        {error && !pending ? ' ⚠' : ''}
      </button>
    </div>
  );
}

export function LookStep({ state, update, project, refresh, run, busy, goTo, w, panels, swarmModel, swarmSteps, swarmCfg, library }:
  StepProps & { swarmModel: string; swarmSteps: number; swarmCfg: number }) {
  const tip = useWizardTips();
  const cast = useMemo(() => castFromPanels(panels), [panels]);
  const [style, setStyle] = useState(project?.settings?.style || '');
  const [blocks, setBlocks] = useState<Record<string, string>>(() => {
    const out: Record<string, string> = {};
    for (const c of project?.settings?.characters || []) out[c.name] = c.prompt_block;
    return out;
  });
  // the project's own model (a preset may bring one); '' = Settings' model
  const [model, setModel] = useState<string>((project?.settings?.model as string | undefined) || '');
  // and its own steps/CFG (a turbo model's preset brings them); unset = Settings'
  const [steps, setSteps] = useState<number | undefined>(project?.settings?.steps || undefined);
  const [cfgScale, setCfgScale] = useState<number | undefined>(project?.settings?.cfgScale || undefined);
  const activeModel = model || swarmModel;
  const guessed = guessPromptFormat(activeModel || '');

  // art-style previews, drawn with the user's model (see stylePreviews.ts)
  const [swarm, setSwarm] = useState<'checking' | 'ok' | 'down'>('checking');
  useEffect(() => {
    api.get<{ connected: boolean }>('/api/assets/swarmui/test')
      .then(d => setSwarm(d.connected ? 'ok' : 'down'))
      .catch(() => setSwarm('down'));
  }, []);
  const previews = useStylePreviews();
  const keyOf = (l: Look) => previewKey(l.model, l.format, l.style, l);
  // each preset is previewed with its own model (in that model's prompt format)
  // and steps/CFG, the custom style with this comic's
  const presetLook = (p: (typeof STYLE_PRESETS)[number]): Look => ({
    style: p.prompt, model: p.model || swarmModel,
    format: p.model ? guessPromptFormat(p.model) : state.promptFormat, steps: p.steps, cfgScale: p.cfgScale,
  });
  const ownLook: Look = { style, model: activeModel, format: state.promptFormat, steps, cfgScale };
  // steps/CFG are always sent: the project's own would otherwise apply to every preview
  const sampling = (l: Look) => ({ steps: l.steps || swarmSteps, cfgScale: l.cfgScale || swarmCfg });
  const drawStyles = (looks: Look[]) => previews.draw(
    looks.map(l => ({
      key: keyOf(l), prompt: previewPrompt(l.format, l.style), model: l.model || undefined,
      format: l.format, ...sampling(l) })),
    { format: state.promptFormat, projectId: project?.id },
  );
  const missing = STYLE_PRESETS.map(presetLook).filter(l => !previews.images[keyOf(l)] && !previews.pending[keyOf(l)]);
  const previewAll = () => { void drawStyles(missing); };
  const canDraw = swarm === 'ok' && !busy;
  const previewProps = {
    keyOf, previews, canDraw,
    onDraw: (l: Look) => { void drawStyles([l]); },
    w, tip,
  };
  const pickPreset = (p: (typeof STYLE_PRESETS)[number]) => {
    setStyle(p.prompt);
    setModel(p.model || '');
    setSteps(p.steps);
    setCfgScale(p.cfgScale);
    if (p.model) update({ promptFormat: guessPromptFormat(p.model) });
  };
  const useDefaultModel = () => { setModel(''); setSteps(undefined); setCfgScale(undefined); };

  // one character alone in the chosen style and model ("Render in this style")
  const lookOf = (n: string) => {
    const lib = findInLibrary(n, library);
    return (blocks[n] || '').trim() || (lib ? libraryLook(lib, state.promptFormat) : '');
  };
  const charKey = (n: string) => `char|${keyOf(ownLook)}|${lookOf(n).toLowerCase()}`;
  const renderChar = (n: string) => {
    void previews.draw([{ key: charKey(n), prompt: characterPrompt(state.promptFormat, lookOf(n), style),
      model: activeModel || undefined, ...sampling(ownLook) }], { format: state.promptFormat, projectId: project?.id });
  };

  const save = () => run('save', async () => {
    if (!project) return;
    const keep = (project.settings?.characters || []).filter(c => !cast.includes(c.name));
    const chars = [
      ...keep,
      ...cast.filter(n => (blocks[n] || '').trim()).map(n => ({ name: n, prompt_block: blocks[n].trim() })),
    ];
    await api.put(`/api/agent/projects/${encodeURIComponent(project.id)}/settings`, {
      // 0 clears the project's steps/CFG (Settings' apply)
      json: { style, characters: chars, model, steps: steps || 0, cfgScale: cfgScale || 0 },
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
              look={presetLook(p)} selected={style === p.prompt} onSelect={() => pickPreset(p)}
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
        {(model || steps || cfgScale) && (
          <div className="wizard-preview-bar">
            {model && <span className="text-sm text-secondary" data-tip={tip.look.model}>{fill(w.look.model, { name: modelLabel(model) })}</span>}
            {(steps || cfgScale) && (
              <span className="text-sm text-secondary" data-tip={tip.look.sampling}>
                {[steps && fill(w.look.steps, { n: steps }), cfgScale && fill(w.look.cfg, { n: cfgScale })].filter(Boolean).join(' · ')}
              </span>
            )}
            <button type="button" className="btn btn-ghost" onClick={useDefaultModel} data-tip={tip.look.useDefaultModel}>
              {w.look.useDefaultModel}
            </button>
          </div>
        )}
        <div className="wizard-custom-style">
          <textarea className="input textarea" rows={2} value={style} placeholder={w.look.stylePlaceholder}
            onChange={e => setStyle(e.target.value)} data-tip={tip.look.style} />
          {style.trim() && !STYLE_PRESETS.some(p => p.prompt === style) && (
            <StyleCard label={w.look.yourStyle} look={ownLook} selected onSelect={() => {}}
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
              const look = lib ? libraryLook(lib, state.promptFormat) : '';
              const ck = charKey(n);
              const rendered = previews.images[ck];
              const rendering = !!previews.pending[ck];
              const failed = previews.errors[ck];
              const hasLook = !!lookOf(n);
              return (
                <div key={n} className="wizard-cast-row">
                  <div className="wizard-char-render">
                    {rendered
                      ? <a href={rendered} target="_blank" rel="noreferrer" className="wizard-char-img">
                          <img src={thumbUrl(rendered, 256)} alt={n} loading="lazy" decoding="async"
                            onError={() => previews.forget(ck)} />
                        </a>
                      : <span className="wizard-char-img">{rendering ? <span className="loading-spinner" /> : <FiUser size={22} />}</span>}
                    <button type="button" className="btn btn-ghost" onClick={() => renderChar(n)}
                      disabled={!canDraw || rendering || !hasLook}
                      data-tip={failed ? `${tip.look.previewFailed} ${failed}` : fill(tip.look.renderChar, { name: n })}>
                      {rendering ? w.look.previewing : !hasLook ? w.look.renderCharNoLook
                        : rendered ? w.look.renderCharAgain : w.look.renderChar}
                      {failed && !rendering ? ' ⚠' : ''}
                    </button>
                  </div>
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
