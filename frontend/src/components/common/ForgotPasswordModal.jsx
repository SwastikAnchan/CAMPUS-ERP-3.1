import React, { useEffect, useRef, useState } from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import { AlertCircle, ArrowLeft, ArrowRight, Check, CircleCheck, Eye, EyeOff, KeyRound, LoaderCircle, Mail, MailCheck, RefreshCw, X } from 'lucide-react';
import { errorMessage } from '../../services/api';
import { forgotPassword, getCaptcha, resetPassword } from '../../services/authService';
import './ForgotPasswordModal.css';

function Secret({ id, label, value, change }) {
  const [visible, show] = useState(false);
  const Icon = visible ? EyeOff : Eye;
  return <div>
    <label htmlFor={id}>{label}</label>
    <div className="rp-field">
      <input id={id} required autoComplete="new-password" type={visible ? 'text' : 'password'}
        value={value} onChange={e => change(e.target.value)} />
      <button type="button" aria-label={(visible ? 'Hide ' : 'Show ') + label.toLowerCase()}
        onClick={() => show(!visible)}><Icon size={18}/></button>
    </div>
  </div>;
}

export default function ForgotPasswordModal(props) {
  return props.isOpen ? <Recovery {...props}/> : null;
}

function Recovery({ onClose, onPasswordResetSuccess }) {
  const [step, go] = useState(1);
  const [email, setEmail] = useState('');
  const [challenge, setChallenge] = useState(null);
  const [version, refresh] = useState(0);
  const [answer, setAnswer] = useState('');
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const panel = useRef(null);
  const trigger = useRef(document.activeElement);
  const address = email.trim();
  const Icon = [null, KeyRound, MailCheck, CircleCheck][step];
  const rules = [
    ['12+ characters', password.length >= 12],
    ['A letter', /[A-Za-z]/.test(password)],
    ['A number', /[0-9]/.test(password)],
  ];

  useEffect(() => {
    if (step !== 1) return;
    let active = true;
    setAnswer('');
    setChallenge(null);
    getCaptcha().then(data => {
      if (active) setChallenge(data);
    }).catch(() => {
      if (active) setError('Could not load the image. Select Refresh to try again.');
    });
    return () => { active = false; };
  }, [step, version]);

  useEffect(() => {
    const node = panel.current;
    node?.querySelector('[data-start]')?.focus({ preventScroll: true });
    if (node) node.scrollTop = 0;
  }, [step]);

  function close() {
    if (busy) return;
    if (step === 3) onPasswordResetSuccess?.(address);
    onClose();
  }

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    if (step === 1 && (!challenge?.captcha_id || !answer.trim())) return setError('Enter the characters in the image.');
    if (step === 2) {
      if (!/^[a-f0-9]{24}$/i.test(code)) return setError('Paste the full 24-character code from your email.');
      if (rules.some(([, met]) => !met)) return setError('Check the password requirements above.');
      if (password !== confirm) return setError('The passwords do not match.');
    }
    setError('');
    setBusy(true);
    try {
      if (step === 1) {
        await forgotPassword({channel: 'EMAIL', destination: address,
          captcha_id: challenge.captcha_id, captcha_solution: answer.trim()});
        setChallenge(null);
        go(2);
      } else {
        await resetPassword({destination: address, code, new_password: password});
        setPassword(''); setConfirm(''); setCode('');
        go(3);
      }
    } catch (err) {
      setError(errorMessage(err, step === 1 ? 'Could not request a code. Try again.' : 'Check the code or request a new one.'));
      if (step === 1) refresh(n => n + 1);
    } finally {
      setBusy(false);
    }
  }

  return <Dialog.Root open onOpenChange={open => { if (!open) close(); }}>
    <Dialog.Portal>
      <Dialog.Overlay className="rp-shade"/>
      <Dialog.Content ref={panel} className="rp-box"
        onOpenAutoFocus={e => { e.preventDefault(); panel.current?.querySelector('[data-start]')?.focus(); }}
        onCloseAutoFocus={e => { e.preventDefault(); trigger.current?.focus(); }}
        onInteractOutside={e => e.preventDefault()}>
        <button type="button" className="rp-close" onClick={close} disabled={busy} aria-label="Close"><X size={19}/></button>
        <header>
          <div className={'rp-icon' + (step === 3 ? ' done' : '')}><Icon size={25}/></div>
          <div>
            <div className="rp-kicker">Account recovery {step < 3 && ' · Step ' + step + ' of 2'}</div>
            <Dialog.Title>{['', 'Reset your password', 'Check your email', 'Password updated'][step]}</Dialog.Title>
          </div>
        </header>
        <Dialog.Description>
          {step === 1 && 'Enter your registered email address to get a recovery code.'}
          {step === 2 && <>If <strong>{address}</strong> is registered, a code will arrive shortly. It expires in 15 minutes.</>}
          {step === 3 && 'Your new password is ready. Use it the next time you sign in.'}
        </Dialog.Description>
        {step === 3 ? <button data-start className="rp-main" onClick={close}>Return to sign in <ArrowRight size={18}/></button> :
          <form onSubmit={submit}>
            <fieldset disabled={busy}>
              {step === 1 ? <>
                <div>
                  <label htmlFor="rp-email">Registered email</label>
                  <div className="rp-field">
                    <Mail size={18}/>
                    <input data-start id="rp-email" autoComplete="email" type="email" placeholder="you@example.com"
                      required maxLength={254} value={email} onChange={e => setEmail(e.target.value)}/>
                  </div>
                </div>
                <div className="rp-check">
                  <div className="rp-row">
                    <label htmlFor="rp-answer">Security check</label>
                    <button type="button" onClick={() => { setError(''); refresh(n => n+1); }}>
                      <RefreshCw size={14}/> Refresh
                    </button>
                  </div>
                  <div className="rp-image">
                    {challenge ? <img alt="Verification characters" src={challenge.captcha_image}/> :
                      <span>{error ? 'Image unavailable' : 'Loading…'}</span>}
                    <input id="rp-answer" required autoComplete="off" spellCheck={false} disabled={!challenge}
                      maxLength={6} value={answer} placeholder="Type code" onChange={e => setAnswer(e.target.value)}/>
                  </div>
                </div>
              </> : <>
                <div>
                  <div className="rp-row">
                    <label htmlFor="rp-code">Recovery code</label>
                    <span>{code.length} / 24</span>
                  </div>
                  <input data-start id="rp-code" required autoComplete="one-time-code" spellCheck={false}
                    placeholder="Paste the 24-character code" value={code}
                    onChange={e => setCode(e.target.value.replace(/\s/g, ''))}/>
                </div>
                <div>
                  <Secret id="rp-new" label="New password" value={password} change={setPassword}/>
                  <ul className="rp-rules">{rules.map(([text, met]) =>
                    <li key={text} className={met ? 'met' : ''}>{met ? <Check size={14} aria-label="Met"/> : '○'} {text}</li>)}</ul>
                </div>
                <Secret id="rp-confirm" label="Confirm password" value={confirm} change={setConfirm}/>
              </>}
              {error && <div role="alert"><AlertCircle size={17}/>{error}</div>}
              <button className="rp-main" type="submit" disabled={busy || (step === 1 && !challenge?.captcha_id)}>
                {busy ? <><LoaderCircle className="animate-spin" size={18}/>{step === 1 ? 'Sending…' : 'Saving…'}</> :
                  <>{step === 1 ? 'Send recovery code' : 'Update password'}<ArrowRight size={18}/></>}
              </button>
              <button type="button" className="rp-back" onClick={() => {
                if (step === 1) return close();
                setCode(''); setPassword(''); setConfirm(''); setError(''); go(1);
              }}><ArrowLeft size={15}/>{step === 1 ? 'Back to sign in' : 'Change email or request a new code'}</button>
            </fieldset>
          </form>}
      </Dialog.Content>
    </Dialog.Portal>
  </Dialog.Root>;
}
