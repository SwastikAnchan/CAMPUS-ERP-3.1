import React, { useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import CaptchaWidget from "../components/common/CaptchaWidget";
import PasswordInput from "../components/common/PasswordInput";
import ForgotPasswordModal from "../components/common/ForgotPasswordModal";

import { names, portalPaths } from "../portals";
import { collegeLogo } from "../utils/branding";
export default function Login({ portal = "student" }) {
  const { user, login, loading, error, setError } = useAuth();
  const [identifier, setIdentifier] = useState("");
  const [otp, setOtp] = useState("");
  const [password, setPassword] = useState("");
  const [captchaId, setCaptchaId] = useState("");
  const [answer, setAnswer] = useState("");
  const [challenge, setChallenge] = useState(0);
  const [recovering, setRecovering] = useState(false);
  const [notice, setNotice] = useState("");

  if (user) return <Navigate to="/" replace />;

  async function signIn(event) {
    event.preventDefault();
    setNotice("");
    try {
      await login(identifier.trim(), password, captchaId, answer, otp, portal);
    } catch {
      setAnswer("");
      setCaptchaId("");
      setChallenge((value) => value + 1);
    }
  }

  return (
    <main className="login-panel min-h-screen grid place-items-center bg-[#0A0D14] p-5 text-white">
      <section className="w-full max-w-md rounded-2xl border border-slate-700 bg-slate-900 p-7 sm:p-9">
        <img
          src={collegeLogo}
          alt="NMAM Institute of Technology"
          className="mb-4 h-auto w-full max-w-80 rounded-md bg-white p-2 object-contain"
        />
        <p className="text-sm text-slate-300">
          NMAM Institute of Technology, Nitte
        </p>
        <h1 className="font-editorial text-3xl font-semibold mt-2">
          {names[portalPaths[portal]]} sign in
        </h1>
        {error && (
          <p
            role="alert"
            className="mt-4 rounded-lg bg-rose-950 p-3 text-sm text-rose-200"
          >
            {error}
          </p>
        )}
        {notice && (
          <p role="status" className="mt-4 text-sm text-emerald-200">
            {notice}
          </p>
        )}
        <form onSubmit={signIn} className="mt-6 space-y-4">
          <label className="block text-sm">
            {portal === "student"
              ? "USN, username or email"
              : "Employee ID, username or email"}
            <input
              type="text"
              required
              autoFocus
              autoComplete="username"
              maxLength={254}
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm"
              value={identifier}
              onChange={(event) => setIdentifier(event.target.value)}
            />
          </label>
          <div>
            <label htmlFor="login-password" className="block mb-2 text-sm">
              Password
            </label>
            <PasswordInput
              id="login-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </div>
          <details className="text-sm">
            <summary className="cursor-pointer">Use authenticator code</summary>
            <input
              className="mt-2 w-full border rounded p-2"
              aria-label="Authenticator code"
              autoComplete="one-time-code"
              inputMode="numeric"
              pattern="[0-9]{6}"
              placeholder="6-digit code"
              value={otp}
              onChange={(e) => setOtp(e.target.value)}
            />
          </details>
          <CaptchaWidget
            theme="light"
            key={challenge}
            onCaptchaChange={setCaptchaId}
            value={answer}
            onChange={setAnswer}
          />
          <button
            type="submit"
            disabled={loading || !captchaId}
            className="w-full rounded-lg bg-white px-4 py-2.5 text-sm font-semibold text-slate-950 disabled:opacity-50"
          >
            {loading ? "Signing in…" : "Sign in"}
          </button>
        </form>
        <div className="mt-5 flex flex-wrap justify-between gap-3 text-sm">
          <button
            type="button"
            className="text-slate-300 underline"
            onClick={() => {
              setError(null);
              setRecovering(true);
            }}
          >
            Forgot password?
          </button>
          {portal === "student" && (
            <>
              <Link to="/signup" className="font-medium text-white underline">Register as Student</Link>
              <Link to="/application" className="text-slate-300 underline">Check application status</Link>
            </>
          )}
        </div>
      </section>
      {recovering && (
        <ForgotPasswordModal
          isOpen
          onClose={() => setRecovering(false)}
          onPasswordResetSuccess={(email) => {
            setIdentifier(email);
            setPassword("");
            setNotice("Password updated. Sign in with your new password.");
          }}
        />
      )}
    </main>
  );
}
