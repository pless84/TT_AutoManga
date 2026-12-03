// The story-writer prompt with a Copy button: in the Create wizard's Story step
// (inline) and in the Comics tab (WriterPromptDialog).
import { useEffect, useRef, useState } from 'react';
import { FiCheck, FiCopy, FiFileText, FiX } from 'react-icons/fi';
import { useTranslation } from '../../hooks/useTranslation';
import { STORY_WRITER_PROMPT } from './storyWriterPrompt';
import './writerPrompt.css';

interface Props {
  hint: string;       // what to do with it, which differs per tab
  copyTip: string;
}

export function WriterPrompt({ hint, copyTip }: Props) {
  const { t } = useTranslation();
  const p = t.writerPrompt;
  const [copied, setCopied] = useState<'' | 'done' | 'select'>('');
  const box = useRef<HTMLTextAreaElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);

  const copy = () => {
    const shown = (s: 'done' | 'select') => {
      setCopied(s);
      clearTimeout(timer.current);
      timer.current = setTimeout(() => setCopied(''), s === 'done' ? 1500 : 4000);
    };
    // no clipboard (plain http on a LAN address) or no permission: select the text for Ctrl+C
    const selectIt = () => { box.current?.focus(); box.current?.select(); shown('select'); };
    if (!navigator.clipboard) return selectIt();
    navigator.clipboard.writeText(STORY_WRITER_PROMPT).then(() => shown('done'), selectIt);
  };

  return (
    <div className="writer-prompt">
      <div className="writer-prompt-head">
        <span className="text-sm text-muted">{hint}</span>
        <button type="button" className="btn btn-secondary" onClick={copy} data-tip={copyTip}>
          {copied === 'done' ? <FiCheck size={14} /> : <FiCopy size={14} />}{' '}
          {copied === 'done' ? p.copied : copied === 'select' ? p.copySelect : p.copy}
        </button>
      </div>
      <textarea ref={box} className="input textarea" readOnly rows={12} value={STORY_WRITER_PROMPT}
        aria-label={p.title} onFocus={e => e.currentTarget.select()} />
    </div>
  );
}

/** The prompt in a modal dialog; Escape or the X closes it. */
export function WriterPromptDialog({ hint, copyTip, onClose }: Props & { onClose: () => void }) {
  const { t } = useTranslation();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
    return () => { if (d?.open) d.close(); };
  }, []);
  return (
    <dialog ref={ref} className="writer-prompt-dialog" aria-labelledby="writer-prompt-title"
      onCancel={e => { e.preventDefault(); onClose(); }}>
      <div className="writer-prompt-title">
        <FiFileText size={14} />
        <b id="writer-prompt-title">{t.writerPrompt.title}</b>
        <button type="button" className="btn btn-ghost btn-icon" onClick={onClose}
          data-tip={`${t.writerPrompt.close} (Esc)`} aria-label={t.writerPrompt.close}>
          <FiX size={14} />
        </button>
      </div>
      <WriterPrompt hint={hint} copyTip={copyTip} />
    </dialog>
  );
}

export const hasWriterPrompt = !!STORY_WRITER_PROMPT;
