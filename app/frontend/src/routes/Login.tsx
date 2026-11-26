import { useEffect, useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router";
import { api } from "../api/client";
import type { Role } from "../api/types";
import { homeFor, useAuth } from "../auth";

// One click per role, in the order the work flows (the public proof, 2026-11-25). Shown only when the server says
// guest sign-in is on; each line is what to try first, from the deck's page 9.
export const GUEST_ROLES: { role: Role; name: string; tryThis: string }[] = [
  { role: "coordinator", name: "Coordinator", tryThis: "Check Claude's draft of a new request, then approve it for dispatch." },
  { role: "dispatcher", name: "Dispatch", tryThis: "Assign the recommended tech, and read why it was recommended." },
  { role: "tech", name: "Tech", tryThis: "On a phone: work the job, take the sign-off and close it." },
  { role: "controller", name: "Controller", tryThis: "Approve the drafted invoice and send it to QuickBooks." },
  { role: "exec", name: "Overview", tryThis: "Watch every job move, and the time each step takes." },
];

// A password pasted from the PDF can carry what a masked field hides: a trailing space, a typographic dash for a
// hyphen, an invisible soft hyphen. Every demo password is plain letters, digits and hyphens, so these are cleaned.
export function cleanPassword(raw: string): string {
  return raw.replace(/[\u00ad\u200b-\u200d\u2060\ufeff]/g, "").replace(/[\u2010-\u2015\u2212]/g, "-").trim();
}

export function Login() {
  const { me, signIn, signInAsGuest } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [shown, setShown] = useState(false);
  const [guests, setGuests] = useState(false);
  useEffect(() => {
    api.guestStatus().then((s) => setGuests(s.enabled)).catch(() => setGuests(false));
  }, []);
  if (me) return <Navigate to={homeFor(me.role)} replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const who = await signIn(email.trim(), cleanPassword(password));
      navigate(homeFor(who.role), { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setBusy(false);
    }
  };

  const asGuest = async (role: Role) => {
    setBusy(true);
    setError(null);
    try {
      const who = await signInAsGuest(role);
      navigate(homeFor(who.role), { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className={guests ? "login login-guests" : "login"}>
      <h1>Kessler Facility Services</h1>
      {guests && (
        <section className="guests" aria-labelledby="try-as">
          <h2 id="try-as">Choose a role</h2>
          <p className="guest-note">
            A proof of concept with synthetic data. Open two roles side by side, each in its own private window, and
            follow one request through. The data resets every&nbsp;night.
          </p>
          <ul>
            {GUEST_ROLES.map((g) => (
              <li key={g.role}>
                <button type="button" className="guest" disabled={busy} onClick={() => void asGuest(g.role)}>
                  <span className="guest-name">{g.name}</span>
                  <span className="guest-try">{g.tryThis}</span>
                </button>
              </li>
            ))}
          </ul>
          <h2 className="password-head">Or sign in with a password</h2>
        </section>
      )}
      <form onSubmit={submit} noValidate>
        <div className="field">
          <label htmlFor="email">Email</label>
          <input id="email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} aria-invalid={error ? true : undefined} />
        </div>
        <div className="field">
          <label htmlFor="password">Password</label>
          <input id="password" type={shown ? "text" : "password"} autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} aria-invalid={error ? true : undefined} />
          <label className="show-password">
            <input type="checkbox" checked={shown} onChange={(e) => setShown(e.target.checked)} /> Show password
          </label>
          <p className="form-message error-line" role="alert">{error}</p>
        </div>
        <button className="primary" type="submit" disabled={busy || !email || !password}>Sign in</button>
      </form>
    </main>
  );
}
