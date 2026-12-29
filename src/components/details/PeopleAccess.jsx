import React, { useId, useState } from 'react';
import { KeyRound, Loader2, LockOpen } from 'lucide-react';
import { realEstateApi } from '@/api/realEstateApi';
import { useI18n } from '@/lib/i18n';

/** Lets the owner of the site see the names of a plot's private clients. */
export default function PeopleAccess({ access, onChange }) {
  const { pick } = useI18n();
  const field = useId();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);
  if (access !== 'open' && access !== 'locked') return null;
  const message = { wrong: pick('Паролата не е вярна.', 'The password is wrong.'), blocked: pick('Твърде много опити. Опитай пак след 15 минути.', 'Too many attempts. Try again in 15 minutes.'), unavailable: pick('Входът не работи в момента.', 'Signing in does not work right now.') }[problem];
  async function send(body) {
    setBusy(true); setProblem(null);
    try {
      const result = await realEstateApi.peopleSession(body);
      if (result === 'open' || result === 'locked') { setPassword(''); setOpen(false); await onChange(); } else setProblem(result);
    } catch { setProblem('unavailable'); } finally { setBusy(false); }
  }
  if (access === 'open') return <button type="button" className="people-access-toggle" disabled={busy} onClick={() => send({ sign_out: true })}><LockOpen size={14} aria-hidden="true" />{pick('Скрий имената (изход)', 'Hide the names (sign out)')}</button>;
  if (!open) return <button type="button" className="people-access-toggle" onClick={() => setOpen(true)}><KeyRound size={14} aria-hidden="true" />{pick('Виж имената с парола', 'See the names with a password')}</button>;
  return <form className="people-access" onSubmit={(event) => { event.preventDefault(); if (password) send({ password }); }}>
    <label htmlFor={field}>{pick('Парола за имената', 'Password for the names')}</label>
    <div><input id={field} type="password" autoComplete="current-password" maxLength={72} value={password} onChange={(event) => setPassword(event.target.value)} aria-invalid={Boolean(problem)} aria-describedby={problem ? `${field}-problem` : undefined} autoFocus />
      <button type="submit" disabled={busy || !password}>{busy ? <Loader2 size={15} className="animate-spin" aria-hidden="true" /> : null}{pick('Покажи', 'Show')}</button></div>
    {problem && <p id={`${field}-problem`} role="alert">{message}</p>}
  </form>;
}
