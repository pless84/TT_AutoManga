import { FiX } from 'react-icons/fi';
import { useState, useEffect } from 'react';
import { useTranslation, fill } from '../../hooks/useTranslation';
import { useSettingsTips } from '../../i18n/tips/settings';
import { changePassword, fetchAuthStatus, fetchGoogleConfig, logout, logoutAll, setAllowedEmails, setPasswordLogin } from '../../auth';
import type { AuthStatus, GoogleConfig } from '../../auth';
import { SET_PASSWORD_CMD } from '../auth/LoginScreen';

/** Settings → Access: the login gate (backend/core/auth.py). */
export function AccessSection() {
  const { t } = useTranslation();
  const tip = useSettingsTips();
  const a = t.auth;
  const [status, setStatus] = useState<AuthStatus | null>(null);
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirmNext, setConfirmNext] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const refresh = () => { fetchAuthStatus().then(setStatus).catch(() => setStatus(null)); };
  useEffect(refresh, []);

  if (!status) return null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (next !== confirmNext) { setMsg({ ok: false, text: a.mismatch }); return; }
    if (next.length < 8) { setMsg({ ok: false, text: a.tooShort }); return; }
    setBusy(true);
    const r = await changePassword(current, next);
    setBusy(false);
    if (r.ok) {
      setCurrent(''); setNext(''); setConfirmNext('');
      setMsg({ ok: true, text: a.passwordChanged });
    } else {
      setMsg({ ok: false, text: r.reason === 'wrong' ? a.wrongCurrent
        : r.reason === 'rate' ? a.rateLimited.replace('{s}', String(r.retryAfter ?? 60))
        : r.detail || a.error });
    }
  };

  const signOutAll = async () => {
    if (!confirm(a.signOutAllConfirm)) return;
    const r = await logoutAll();
    if (r.ok) {
      setMsg({ ok: true, text: a.signedOutAll });
      if (!status.local) window.location.reload();
    } else setMsg({ ok: false, text: r.detail || a.error });
  };

  const signOut = async () => {
    await logout();
    window.location.reload();
  };

  return (
    <div className="settings-section card">
      <h4>{a.accessTitle}</h4>
      <p className="text-sm text-secondary mb-md">{a.accessDesc}</p>

      {status.local && <p className="access-note">{a.localNote}</p>}
      {!status.local && status.authenticated && (
        <p className="access-note">{status.email ? fill(a.signedInAs, { email: status.email }) : a.remoteNote}</p>
      )}

      <GoogleAccess onChange={refresh} />

      {!status.configured ? (
        <div className="form-group">
          <p className="text-sm text-secondary mb-sm">{a.notConfigured}</p>
          <code className="access-code">{SET_PASSWORD_CMD}</code>
        </div>
      ) : (
        <>
          <form onSubmit={submit} className="access-form">
            <input type="text" name="username" autoComplete="username" value="automanga"
                   readOnly hidden />
            <div className="form-row">
              <div className="form-group">
                <label htmlFor="access-current">{a.currentPassword}</label>
                <input data-tip={tip.currentPassword} id="access-current" className="input" type="password"
                       autoComplete="current-password" value={current} required
                       onChange={(e) => setCurrent(e.target.value)} />
              </div>
              <div className="form-group">
                <label htmlFor="access-new">{a.newPassword}</label>
                <input data-tip={tip.newPassword} id="access-new" className="input" type="password"
                       autoComplete="new-password" minLength={8} value={next} required
                       onChange={(e) => setNext(e.target.value)} />
              </div>
              <div className="form-group">
                <label htmlFor="access-confirm">{a.confirmPassword}</label>
                <input data-tip={tip.confirmPassword} id="access-confirm" className="input" type="password"
                       autoComplete="new-password" minLength={8} value={confirmNext} required
                       onChange={(e) => setConfirmNext(e.target.value)} />
              </div>
            </div>
            <div className="access-actions">
              <button data-tip={tip.changePassword} type="submit" className="btn btn-primary"
                      disabled={busy || !current || !next || !confirmNext}>
                {a.changePassword}
              </button>
              {!status.local && status.authenticated && (
                <button data-tip={tip.signOut} type="button" className="btn btn-secondary" onClick={signOut}>
                  {a.signOut}
                </button>
              )}
              <button data-tip={tip.signOutAll} type="button" className="btn btn-secondary" onClick={signOutAll}>
                {a.signOutAll}
              </button>
            </div>
          </form>
        </>
      )}
      {msg && (
        <p className={`access-msg ${msg.ok ? 'access-msg--ok' : 'access-msg--err'}`} role="status">
          {msg.text}
        </p>
      )}
      <style>{`
        .access-note {
          font-size: 13px;
          color: var(--text-primary);
          background: var(--bg-tertiary);
          border: 1px solid var(--border-default);
          border-radius: var(--radius-sm);
          padding: var(--space-sm) var(--space-md);
          margin-bottom: var(--space-md);
        }
        .access-code {
          display: block;
          padding: var(--space-sm) var(--space-md);
          border-radius: var(--radius-sm);
          background: var(--bg-tertiary);
          border: 1px solid var(--border-default);
          color: var(--text-primary);
          font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
          font-size: 12px;
          word-break: break-all;
          user-select: all;
        }
        .access-form .input { width: 100%; }
        .access-actions { display: flex; flex-wrap: wrap; gap: var(--space-sm); }
        .access-msg { font-size: 13px; margin-top: var(--space-md); }
        .access-msg--ok { color: var(--success); }
        .access-msg--err { color: var(--error); }
        .access-google { border-top: 1px solid var(--border-default); padding-top: var(--space-md); margin-bottom: var(--space-md); }
        .access-google h5 { font-size: 14px; font-weight: 600; margin: 0 0 var(--space-xs); }
        .access-emails { list-style: none; padding: 0; margin: 0 0 var(--space-sm); display: flex; flex-direction: column; gap: var(--space-xs); }
        .access-emails li { display: flex; align-items: center; justify-content: space-between; gap: var(--space-sm);
          font-size: 13px; padding: var(--space-xs) var(--space-sm); border: 1px solid var(--border-default);
          border-radius: var(--radius-sm); background: var(--bg-tertiary); overflow-wrap: anywhere; }
        .access-email-add { display: flex; gap: var(--space-sm); }
        .access-email-add .input { flex: 1; min-width: 0; }
        .access-toggle-row { display: flex; align-items: center; gap: var(--space-sm); margin-top: var(--space-md); }
      `}</style>
    </div>
  );
}

const SET_GOOGLE_CMD = '.venv/bin/python -m backend.core.auth set-google';
const SET_PUBLIC_URL_CMD = '.venv/bin/python -m backend.core.auth set-public-url https://<public host>';
const EMAIL_RE = /^[^@\s<>()[\],;:"]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/;

/** Settings → Access → Sign in with Google: allowed accounts and the
    password-login switch (backend/api/auth_google.py; docs/GOOGLE_LOGIN.md). */
function GoogleAccess({ onChange }: { onChange: () => void }) {
  const { t } = useTranslation();
  const tip = useSettingsTips();
  const a = t.auth;
  const [cfg, setCfg] = useState<GoogleConfig | null>(null);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const load = () => { fetchGoogleConfig().then(setCfg).catch(() => setCfg(null)); };
  useEffect(load, []);

  if (!cfg) return null;

  const saveEmails = async (emails: string[]) => {
    setBusy(true);
    const r = await setAllowedEmails(emails);
    setBusy(false);
    if (r.ok) {
      setMsg({ ok: true, text: a.saved });
      setDraft('');
      load();
      onChange();
    } else setMsg({ ok: false, text: r.detail || a.error });
  };

  const add = (e: React.FormEvent) => {
    e.preventDefault();
    const email = draft.trim().toLowerCase();
    if (!EMAIL_RE.test(email)) { setMsg({ ok: false, text: a.invalidEmail }); return; }
    if (cfg.allowedEmails.includes(email)) { setDraft(''); return; }
    saveEmails([...cfg.allowedEmails, email]);
  };

  const togglePassword = async (enabled: boolean) => {
    setBusy(true);
    const r = await setPasswordLogin(enabled);
    setBusy(false);
    if (r.ok) { setMsg({ ok: true, text: a.saved }); load(); onChange(); }
    else setMsg({ ok: false, text: r.detail || a.error });
  };

  return (
    <div className="access-google">
      <h5>{a.googleTitle}</h5>
      {!cfg.configured ? (
        <div className="form-group">
          <p className="text-sm text-secondary mb-sm">{a.googleNotConfigured}</p>
          <code className="access-code">{SET_GOOGLE_CMD}</code>
        </div>
      ) : !cfg.publicUrl ? (
        <div className="form-group">
          <p className="text-sm text-secondary mb-sm">{a.googleNoPublicUrl}</p>
          <code className="access-code">{SET_PUBLIC_URL_CMD}</code>
        </div>
      ) : (
        <>
          <p className="text-sm text-secondary mb-sm">{fill(a.googleDesc, { url: cfg.publicUrl })}</p>
          <div className="form-group">
            <label>{a.redirectUri}</label>
            <code className="access-code">{cfg.redirectUri}</code>
          </div>
        </>
      )}

      {(cfg.configured || cfg.allowedEmails.length > 0) && (
        <div className="form-group">
          <label htmlFor="access-email">{a.allowedEmails}</label>
          {cfg.allowedEmails.length === 0
            ? <p className="text-sm text-secondary mb-sm">{a.noEmails}</p>
            : (
              <ul className="access-emails">
                {cfg.allowedEmails.map((email) => (
                  <li key={email}>
                    <span>{email}</span>
                    <button data-tip={tip.removeEmail} type="button" className="btn btn-ghost btn-icon" disabled={busy}
                            aria-label={fill(a.removeEmail, { email })}
                            onClick={() => saveEmails(cfg.allowedEmails.filter((x) => x !== email))}>
                      <FiX size={14} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          <form className="access-email-add" onSubmit={add}>
            <input data-tip={tip.addEmailField} id="access-email" className="input" type="email" autoComplete="off"
                   placeholder={a.emailPlaceholder} value={draft}
                   onChange={(e) => setDraft(e.target.value)} />
            <button data-tip={tip.addEmail} type="submit" className="btn btn-secondary" disabled={busy || !draft.trim()}>
              {a.addEmail}
            </button>
          </form>
        </div>
      )}

      {cfg.password && (
        <div className="access-toggle-row">
          <label className="toggle-switch">
            <input data-tip={tip.passwordLogin} type="checkbox" checked={cfg.passwordLogin} disabled={busy}
                   aria-label={a.passwordLoginToggle}
                   onChange={(e) => togglePassword(e.target.checked)} />
            <span className="toggle-slider"></span>
          </label>
          <span className="text-sm">{a.passwordLoginToggle}</span>
        </div>
      )}
      {cfg.password && <p className="text-sm text-secondary">{a.passwordLoginHint}</p>}

      {msg && (
        <p className={`access-msg ${msg.ok ? 'access-msg--ok' : 'access-msg--err'}`} role="status">
          {msg.text}
        </p>
      )}
    </div>
  );
}
