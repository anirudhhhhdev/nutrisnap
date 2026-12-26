import { AlertTriangle, Download } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, download, tokenStore } from "../lib/api";
import { useAuth } from "../lib/auth";
import { DEMO_EMAIL } from "../lib/demo";
import { passwordProblem } from "../lib/password";
import { useToast } from "./Toast";

const message = (e: unknown) => (e instanceof ApiError ? e.message : "Couldn't reach the server. Try again.");

export default function AccountPanel() {
  const { user, logout } = useAuth();
  const toast = useToast();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [delPassword, setDelPassword] = useState("");
  const [typed, setTyped] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ where: "password" | "data" | "delete"; text: string } | null>(null);
  const demo = user?.email === DEMO_EMAIL;

  const run = async (where: "password" | "data" | "delete", job: () => Promise<void>) => {
    setBusy(true); setError(null);
    try { await job(); } catch (e) { setError({ where, text: message(e) }); } finally { setBusy(false); }
  };
  const errorAt = (where: string) => error?.where === where && (
    <div className="alert alert-error" role="alert"><AlertTriangle aria-hidden="true" />{error.text}</div>
  );

  const changePassword = (e: React.FormEvent) => {
    e.preventDefault();
    const problem = passwordProblem(next);
    if (problem) { setError({ where: "password", text: problem }); return; }
    void run("password", async () => {
      const r = await api<{ token: string }>("/api/auth/change-password", { method: "POST", json: { current_password: current, new_password: next } });
      tokenStore.set(r.token); // the old token was revoked, along with every other device's
      setCurrent(""); setNext("");
      toast("Password changed. Other devices were signed out.");
    });
  };
  const signOutEverywhere = () => run("password", async () => { await api("/api/auth/logout-all", { method: "POST" }); logout(); });
  const save = (format: "json" | "csv") => run("data", () => download(`/api/auth/export?format=${format}`, `nutrisnap-export.${format}`));
  const remove = (e: React.FormEvent) => {
    e.preventDefault();
    void run("delete", async () => {
      await api("/api/auth/me", { method: "DELETE", json: { password: delPassword, confirm: "DELETE" } });
      logout();
    });
  };

  return (
    <section className="panel account" aria-labelledby="account-h">
      <div className="panel-head"><h2 id="account-h">Account and your data</h2></div>
      {demo && <p className="small muted">This is the shared demo account, so its password can’t be changed and it can’t be deleted. <Link to="/register" onClick={logout}>Sign up free</Link> for your own.</p>}

      <h3 className="sub">Download my data</h3>
      <p className="small muted">Everything we hold about you except photos: profile, meals, your own foods and corrections (JSON), or just the meals as a table (CSV).</p>
      <div className="btn-row">
        <button className="btn btn-sm" onClick={() => save("json")} disabled={busy}><Download aria-hidden="true" /> JSON</button>
        <button className="btn btn-sm" onClick={() => save("csv")} disabled={busy}><Download aria-hidden="true" /> CSV (meals)</button>
      </div>
      {errorAt("data")}

      {!demo && <>
        <h3 className="sub">Change password</h3>
        <form className="account-form" onSubmit={changePassword}>
          <label className="field"><span>Current password</span>
            <input className="input" type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} required />
          </label>
          <label className="field"><span>New password</span>
            <input className="input" type="password" autoComplete="new-password" minLength={8} value={next} onChange={(e) => setNext(e.target.value)} required />
          </label>
          <div className="btn-row">
            <button className="btn btn-sm btn-primary" type="submit" disabled={busy}>Change password</button>
            <button className="btn btn-sm" type="button" onClick={signOutEverywhere} disabled={busy}>Sign out on all devices</button>
          </div>
          {errorAt("password")}
        </form>

        <h3 className="sub">Delete account</h3>
        {!deleting ? (
          <button className="btn btn-sm btn-danger" onClick={() => setDeleting(true)}>Delete my account…</button>
        ) : (
          <form className="account-form" onSubmit={remove}>
            <p className="small">This deletes your account, meals, photos, your own foods and everything learned from your corrections. It can’t be undone. You may want to download your data first.</p>
            <label className="field"><span>Password</span>
              <input className="input" type="password" autoComplete="current-password" value={delPassword} onChange={(e) => setDelPassword(e.target.value)} required />
            </label>
            <label className="field"><span>Type DELETE to confirm</span>
              <input className="input" value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" required />
            </label>
            <div className="btn-row">
              <button className="btn btn-sm" type="button" onClick={() => { setDeleting(false); setTyped(""); setDelPassword(""); setError(null); }}>Cancel</button>
              <button className="btn btn-sm btn-primary btn-destructive" type="submit" disabled={busy || typed !== "DELETE" || !delPassword}>Delete everything</button>
            </div>
            {errorAt("delete")}
          </form>
        )}
      </>}
    </section>
  );
}
