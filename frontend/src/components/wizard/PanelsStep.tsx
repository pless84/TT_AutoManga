import { useState } from 'react';
import { FiArrowUp, FiArrowDown, FiPlus, FiTrash2 } from 'react-icons/fi';
import { fill } from '../../hooks/useTranslation';
import { useWizardTips } from '../../i18n/tips/wizard';
import type { Panel } from '../../types';
import { emptyScenes, movePanel, newPanel, parseNames, castSuggestions } from './wizardLogic';
import { api } from '../../api/client';
import { thumbUrl } from '../../api/thumbs';
import { Nav, Tip, type StepProps } from './wizardShared';

const SHOTS = ['', 'wide', 'medium', 'close-up', 'extreme-close-up', 'splash'] as const;

export function PanelsStep({ state, project, refresh, run, busy, goTo, w, panels: saved, library }: StepProps) {
  const tip = useWizardTips();
  const [list, setList] = useState<Panel[]>(() => (saved.length ? saved : [newPanel([])]));
  const [charText, setCharText] = useState<Record<string, string>>({});

  const namesOf = (p: Panel) => charText[p.id] ?? (p.characters || []).join(', ');
  const comicCast = parseNames(list.map(namesOf).join(','));
  const addName = (p: Panel, name: string) =>
    setCharText(c => ({ ...c, [p.id]: [...parseNames(namesOf(p)), name].join(', ') }));

  const edit = (i: number, patch: Partial<Panel>) =>
    setList(l => l.map((p, j) => (j === i ? { ...p, ...patch } : p)));

  const empty = emptyScenes(list);

  const save = () => run('save', async () => {
    if (!project) return;
    const body = list.map((p, i) => {
      const out: Panel = { ...p, order: i, characters: parseNames(charText[p.id] ?? (p.characters || []).join(', ')) };
      if (!out.shot) delete out.shot;
      return out;
    });
    await api.put(`/api/agent/projects/${encodeURIComponent(project.id)}/panels`, { json: { panels: body } });
    await refresh(state.projectId);
    goTo('look');
  });

  return (
    <div className="wizard-body">
      <Tip>{w.panels.tip}</Tip>
      <div className="wizard-panels">
        {list.map((p, i) => (
          <div key={p.id} className="wizard-panel">
            <div className="wizard-panel-head">
              <span className="badge">{fill(w.panels.panelN, { n: i + 1 })}</span>
              <div className="wizard-panel-tools">
                <button type="button" className="btn btn-ghost" data-tip={tip.panels.up} aria-label={w.panels.up}
                  disabled={i === 0} onClick={() => setList(l => movePanel(l, i, i - 1))}><FiArrowUp size={14} /></button>
                <button type="button" className="btn btn-ghost" data-tip={tip.panels.down} aria-label={w.panels.down}
                  disabled={i === list.length - 1} onClick={() => setList(l => movePanel(l, i, i + 1))}><FiArrowDown size={14} /></button>
                <button type="button" className="btn btn-ghost" data-tip={tip.panels.remove} aria-label={w.panels.remove}
                  disabled={list.length === 1} onClick={() => setList(l => l.filter((_, j) => j !== i))}><FiTrash2 size={14} /></button>
              </div>
            </div>
            <div className="wizard-panel-grid">
              {p.image && <img className="wizard-panel-thumb" src={thumbUrl(p.image, 256)} alt="" loading="lazy" decoding="async" />}
              <label className="wizard-field wizard-span">
                <span>{w.panels.scene}</span>
                <textarea className={`input textarea ${!p.scene.trim() ? 'is-missing' : ''}`} rows={2} value={p.scene}
                  placeholder={w.panels.scenePlaceholder} onChange={e => edit(i, { scene: e.target.value })} data-tip={tip.panels.scene} />
              </label>
              <label className="wizard-field">
                <span>{w.panels.characters}</span>
                <input className="input" placeholder={w.panels.charactersPlaceholder} data-tip={tip.panels.characters}
                  value={namesOf(p)}
                  onChange={e => setCharText(c => ({ ...c, [p.id]: e.target.value }))} />
                {(() => {
                  const offer = castSuggestions(parseNames(namesOf(p)), state.cast, comicCast, library);
                  return offer.length > 0 && (
                    <span className="wizard-suggest">
                      {offer.map(name => (
                        <button key={name} type="button" className="wizard-chip wizard-chip-sm"
                          onClick={() => addName(p, name)} data-tip={fill(tip.panels.addCharacter, { name })}>
                          + {name}
                        </button>
                      ))}
                    </span>
                  );
                })()}
              </label>
              <label className="wizard-field">
                <span>{w.panels.shot}</span>
                <select className="input" value={p.shot || ''} onChange={e => edit(i, { shot: e.target.value || undefined })} data-tip={tip.panels.shot}>
                  {SHOTS.map(s => <option key={s} value={s}>{w.shots[s || 'auto']}</option>)}
                </select>
              </label>
              <label className="wizard-field wizard-span">
                <span>{w.panels.dialogue}</span>
                <textarea className="input textarea" rows={2} value={p.dialogue}
                  placeholder={w.panels.dialoguePlaceholder} onChange={e => edit(i, { dialogue: e.target.value })} data-tip={tip.panels.dialogue} />
              </label>
            </div>
          </div>
        ))}
      </div>
      <button type="button" className="btn btn-secondary wizard-add" onClick={() => setList(l => [...l, newPanel(l)])} data-tip={tip.panels.add}>
        <FiPlus size={16} /> {w.panels.add}
      </button>
      {empty.length > 0 && <p className="text-sm wizard-warn">{fill(w.panels.needScene, { list: empty.join(', ') })}</p>}
      <Nav busy={busy} back={() => goTo('story')} next={save} nextDisabled={empty.length > 0} />
    </div>
  );
}
