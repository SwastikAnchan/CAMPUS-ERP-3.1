import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { applicationApi, errorMessage } from '../services/api';
import CaptchaWidget from '../components/common/CaptchaWidget';
import { ApplicationForm } from './Signup';

const input = 'block w-full rounded-lg border border-slate-300 bg-white px-3 py-2';
const button = 'rounded-lg bg-slate-900 px-4 py-2 text-sm text-white disabled:opacity-50';

export default function ApplicationStatus() {
  const [application, setApplication] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState('password');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [captchaId, setCaptchaId] = useState('');
  const [answer, setAnswer] = useState('');
  const [challenge, setChallenge] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    applicationApi.get('/auth/application/me', { signal: controller.signal })
      .then(({ data }) => setApplication(data))
      .catch(failure => {
        if (!controller.signal.aborted && failure.response?.status !== 401) {
          setError(errorMessage(failure, 'Could not load application status.'));
        }
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, []);

  function refreshChallenge() {
    setCaptchaId('');
    setAnswer('');
    setChallenge(value => value + 1);
  }

  async function signIn(event) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    const verification = { captcha_id: captchaId, captcha_solution: answer };
    setBusy(true);
    setError('');
    setNotice('');
    try {
      if (mode === 'request-code') {
        const { data } = await applicationApi.post('/auth/application/recovery', { ...fields, ...verification });
        setNotice(data.message);
        setMode('code');
      } else {
        const { data } = await applicationApi.post('/auth/application/login', {
          ...fields, ...verification, recovery: mode === 'code',
        });
        setApplication(data);
      }
    } catch (failure) {
      setError(errorMessage(failure, 'Could not access your application.'));
    } finally {
      refreshChallenge();
      setBusy(false);
    }
  }

  async function signOut() {
    try {
      await applicationApi.post('/auth/application/logout');
      setApplication(null);
      setMode('password');
      setNotice('');
      setError('');
    } catch (failure) {
      setError(errorMessage(failure, 'Could not sign out. Try again.'));
    }
  }

  return <main className="min-h-screen bg-slate-100 px-4 py-8 text-slate-900">
    <section className="mx-auto max-w-3xl space-y-5 rounded-2xl border border-slate-200 bg-white p-6 sm:p-9">
      <h1 className="font-editorial text-3xl font-semibold">Student application</h1>
      {error && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-rose-800">{error}</p>}
      {notice && <p role="status" className="rounded-lg bg-slate-100 p-3">{notice}</p>}
      {loading ? <p role="status">Checking application session…</p> : application ? <>
        <p>Status <strong className="capitalize">{application.status.toLowerCase()}</strong></p>
        {application.status === 'PENDING' && <p>Your application is awaiting review.</p>}
        {application.status === 'APPROVED' && <p>Your account is ready. <Link className="underline" to="/login">Sign in to the student portal</Link>.</p>}
        {application.status === 'REJECTED' && <>
          <div className="rounded-lg bg-amber-50 p-3">
            <h2 className="font-semibold">Reason for rejection</h2>
            <p>{application.reason || 'Contact campus administration for the reason.'}</p>
          </div>
          <ApplicationForm application={application} onSaved={setApplication} />
        </>}
        <button className="text-sm underline" type="button" onClick={signOut}>Sign out of application</button>
      </> : <>
        <p className="text-sm">Use the details you originally submitted.</p>
        <form key={mode} className="max-w-md space-y-4" onSubmit={signIn}>
          {mode === 'request-code' ? <>
            <label className="block">Original email<input className={input} name="email" type="email" maxLength={254} required /></label>
            <label className="block">Original USN<input className={input} name="usn" maxLength={40} required /></label>
          </> : <>
            <label className="block">Original email or USN<input className={input} name="identifier" autoComplete="username" maxLength={254} required /></label>
            <label className="block">{mode === 'code' ? 'Recovery code' : 'Application password'}
              <input className={input} name="credential" type={mode === 'code' ? 'text' : 'password'}
                autoComplete={mode === 'code' ? 'one-time-code' : 'current-password'} maxLength={128} required />
            </label>
          </>}
          <CaptchaWidget key={challenge} theme="light" onCaptchaChange={setCaptchaId} value={answer} onChange={setAnswer} />
          <button className={button} disabled={busy || !captchaId || !answer}>
            {busy ? 'Please wait…' : mode === 'request-code' ? 'Send recovery code' : 'Sign in to application'}
          </button>
        </form>
        <div className="flex flex-wrap gap-4 text-sm underline">
          {Object.entries({ password: 'Use password', 'request-code': 'Recover an older rejected application', code: 'Use recovery code' })
            .filter(([value]) => value !== mode)
            .map(([value, label]) => <button type="button" key={value} disabled={busy}
              onClick={() => { setError(''); setMode(value); refreshChallenge(); }}>{label}</button>)}
        </div>
      </>}
      <Link className="inline-block text-sm underline" to="/login">Back to student login</Link>
    </section>
  </main>;
}
