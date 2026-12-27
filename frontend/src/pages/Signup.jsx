import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { applicationApi, errorMessage } from '../services/api';
import CaptchaWidget from '../components/common/CaptchaWidget';

const inputClass = 'w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm';
const phone = { pattern: '\\+?[1-9][0-9]{9,14}', title: 'Include 10 to 15 digits with an optional leading +' };

function Field({ name, label, type = 'text', options, required = true, defaultValue, ...props }) {
  return <label className="block space-y-1 text-sm font-medium">
    <span>{label}{!required && <span className="text-slate-500"> (optional)</span>}</span>
    {options ? <select name={name} required={required} defaultValue={defaultValue ?? ""} className={inputClass}>
      <option value="" disabled>Select</option>
      {options.map(option => <option key={option} value={option}>{String(option).replaceAll('_', ' ')}</option>)}
    </select> : <input name={name} type={type} required={required} className={inputClass} defaultValue={defaultValue} {...props} />}
  </label>;
}

function fileBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(',')[1]);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

export function ApplicationForm({ application, onSaved }) {
  const editing = Boolean(application);
  const fields = application?.form ?? {};
  const [options, setOptions] = useState(null);
  const [captchaId, setCaptchaId] = useState('');
  const [answer, setAnswer] = useState('');
  const [challenge, setChallenge] = useState(0);
  const [error, setError] = useState('');
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api.get('/auth/registration-options').then(response => setOptions(response.data))
      .catch(() => setError('Could not load registration options. Refresh the page to try again.'));
  }, []);

  async function submit(event) {
    event.preventDefault();
    const payload = Object.fromEntries(new FormData(event.currentTarget));
    const photo = payload.photo;
    delete payload.photo;
    setError('');
    if (payload.password && (!/\p{L}/u.test(payload.password) || !/\p{Nd}/u.test(payload.password))) {
      setError('Your password needs at least one letter and one number.');
      return;
    }
    if (photo?.size > 512 * 1024 || (photo?.size && !['image/png', 'image/jpeg'].includes(photo.type))) {
      setError('Choose a JPEG or PNG up to 512 KB.');
      return;
    }
    setBusy(true);
    try {
      if (photo?.size) payload.photo = await fileBase64(photo);
      if (!payload.guardian_email) payload.guardian_email = null;
      if (editing) {
        if (!payload.password) delete payload.password;
        const { data } = await applicationApi.patch('/auth/application/me', payload);
        onSaved(data);
      } else {
        const { data } = await api.post('/auth/register', {
          ...payload, captcha_id: captchaId, captcha_solution: answer,
        });
        setStatus(data.message);
      }
    } catch (failure) {
      setError(errorMessage(failure, 'Could not submit your application.'));
      setAnswer('');
      setCaptchaId('');
      setChallenge(value => value + 1);
    } finally {
      setBusy(false);
    }
  }

  return <>
      {error && <p role="alert" className="my-3 bg-rose-50 text-rose-800 p-3 rounded-lg text-sm">{error}</p>}
      {status ? <p role="status" className="my-5 rounded-lg bg-emerald-50 p-4">{status}</p> : options && (
        <form onSubmit={submit} className="space-y-5">
          <fieldset className="grid gap-3 sm:grid-cols-2">
            <legend className="mb-3 font-semibold">Personal details</legend>
            <Field name="full_name" defaultValue={fields.full_name} label="Full name" minLength={2} maxLength={160} />
            <Field name="date_of_birth" defaultValue={fields.date_of_birth} label="Date of birth" type="date" max={new Date().toISOString().slice(0, 10)} />
            <Field name="gender" defaultValue={fields.gender} label="Gender" options={['Female', 'Male', 'Non-binary', 'Other', 'Prefer not to say']} />
            <Field name="phone" defaultValue={fields.phone} label="Phone" type="tel" {...phone} />
            <Field name="email" defaultValue={fields.email} label="Email" type="email" maxLength={254} />
            <Field name="address" defaultValue={fields.address} label="Address" minLength={5} maxLength={800} />
            <Field name="guardian_name" defaultValue={fields.guardian_name} label="Guardian name" minLength={2} maxLength={160} />
            <Field name="guardian_phone" defaultValue={fields.guardian_phone} label="Guardian phone" type="tel" {...phone} />
            <Field name="guardian_email" defaultValue={fields.guardian_email} label="Guardian email" required={false} type="email" maxLength={254} />
            <Field name="blood_group" defaultValue={fields.blood_group} label="Blood group" options={['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'Unknown']} />
            <Field name="photo" label="Photo, JPEG or PNG up to 512 KB" type="file" accept="image/jpeg,image/png" required={false} />
          </fieldset>
          <fieldset className="grid gap-3 sm:grid-cols-2">
            <legend className="mb-3 font-semibold">College details</legend>
            <Field name="usn" defaultValue={fields.usn} label="USN / roll number" pattern={'[A-Za-z0-9][A-Za-z0-9\\-]{3,39}'} />
            <Field name="branch" defaultValue={fields.branch} label="Branch" options={options.branches} />
            <Field name="semester" defaultValue={fields.semester} label="Semester" options={options.semesters} />
            <Field name="section" defaultValue={fields.section} label="Section" options={options.sections} />
            <Field name="admission_year" label="Admission year" type="number" min={1990} max={options.suggested_year + 1} defaultValue={fields.admission_year ?? options.suggested_year} />
            <Field name="admission_type" defaultValue={fields.admission_type} label="Admission type" options={options.admission_types} />
            <Field name="previous_qualification" defaultValue={fields.previous_qualification} label="Previous qualification" minLength={2} maxLength={160} />
            <Field name="password" label={editing ? "New password (12+ characters)" : "Password (12+ characters)"} required={!editing || application.password_required} type="password" minLength={12} maxLength={128} autoComplete="new-password" />
          </fieldset>
          {!editing && <CaptchaWidget key={challenge} theme="light" onCaptchaChange={setCaptchaId} value={answer} onChange={setAnswer} />}
          <button disabled={busy || (!editing && !captchaId)} className="rounded-lg bg-slate-900 px-4 py-2 text-sm text-white disabled:opacity-50">
            {busy ? 'Submitting…' : editing ? 'Resubmit application' : 'Submit application'}
          </button>
        </form>
      )}
  </>;
}

export default function Signup() {
  return <main className="min-h-screen bg-slate-100 px-4 py-8 text-slate-900">
    <section className="mx-auto max-w-3xl rounded-2xl border border-slate-200 bg-white p-6 sm:p-9">
      <p className="text-sm text-slate-600">NMAM Institute of Technology, Nitte</p>
      <h1 className="font-editorial text-3xl font-semibold mt-1">Register as Student</h1>
      <p className="my-4 text-sm text-slate-600">Campus administration reviews each application before activating the account.</p>
      <ApplicationForm />
      <div className="mt-5 flex flex-wrap gap-4 text-sm underline">
        <Link to="/application">Check or correct an application</Link>
        <Link to="/login">Back to sign in</Link>
      </div>
    </section>
  </main>;
}
