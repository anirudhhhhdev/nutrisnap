import { AlertTriangle, Check, LogOut } from "lucide-react";
import { Link } from "react-router-dom";
import AccountPanel from "../components/AccountPanel";
import ConfirmDialog from "../components/ConfirmDialog";
import { useToast } from "../components/Toast";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../lib/api";
import { useAuth } from "../lib/auth";
import { kcal } from "../lib/nutrition";
import type { Eligibility, Profile as P, ProfileResp, Targets } from "../lib/types";

const DEFAULTS: P = { targets_enabled: true, age: 25, sex: "female", height_cm: 160, weight_kg: 60, activity: "light", goal: "maintain" };
const SEXES: { key: P["sex"]; label: string }[] = [
  { key: "female", label: "Female" }, { key: "male", label: "Male" }, { key: "unspecified", label: "Prefer not to say" },
];
const GOALS: { key: P["goal"]; label: string }[] = [
  { key: "lose", label: "Lose weight" }, { key: "maintain", label: "Maintain" }, { key: "gain", label: "Gain" },
];

export default function Profile() {
  const { user, refresh, logout } = useAuth();
  const nav = useNavigate();
  const [form, setForm] = useState<P>(DEFAULTS);
  const [levels, setLevels] = useState<ProfileResp["activity_levels"]>([]);
  const [targets, setTargets] = useState<Targets | null>(null);
  const [elig, setElig] = useState<Eligibility | null>(null);
  const [saved, setSaved] = useState(false);
  const [hasSaved, setHasSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [learned, setLearned] = useState<{ food: string; was_predicted_as: string | null; count: number }[]>([]);
  const [learnedTotal, setLearnedTotal] = useState(0);
  const [forgetting, setForgetting] = useState(false);
  const toast = useToast();

  useEffect(() => {
    api<ProfileResp>("/api/profile").then((r) => {
      setLevels(r.activity_levels);
      if (r.profile) { setForm({ ...DEFAULTS, ...r.profile }); setHasSaved(true); }
      setTargets(r.targets);
      setElig(r.eligibility ?? null);
    }).catch(() => setError("Couldn't load your profile."));
    api<{ items: typeof learned; total: number }>("/api/corrections").then((r) => { setLearned(r.items); setLearnedTotal(r.total ?? 0); }).catch(() => undefined);
  }, []);

  // live preview
  const enabled = form.targets_enabled !== false;
  const payload = enabled ? { ...form, targets_enabled: true } : { targets_enabled: false };
  const valid = !enabled || (form.age >= 13 && form.age <= 100 && form.height_cm >= 120 && form.height_cm <= 230 && form.weight_kg >= 30 && form.weight_kg <= 250);
  const key = JSON.stringify(payload);
  useEffect(() => {
    if (!valid) return;
    const t = setTimeout(() => {
      api<{ targets: Targets | null; eligibility: Eligibility }>("/api/profile/estimate", { method: "POST", json: JSON.parse(key) })
        .then((r) => { setTargets(r.targets); setElig(r.eligibility); }).catch(() => undefined);
    }, 250);
    return () => clearTimeout(t);
  }, [key, valid]);
  const allowed = elig?.allowed_goals ?? ["lose", "maintain", "gain"];
  const goalOk = !enabled || allowed.includes(form.goal);

  const set = <K extends keyof P>(k: K, v: P[K]) => { setForm((f) => ({ ...f, [k]: v })); setSaved(false); };
  const num = (k: "age" | "height_cm" | "weight_kg") => (e: React.ChangeEvent<HTMLInputElement>) => set(k, Number(e.target.value));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setError(null);
    try {
      const r = await api<ProfileResp>("/api/profile", { method: "PUT", json: payload });
      setTargets(r.targets); setElig(r.eligibility ?? null); setSaved(true);
      const first = !user?.has_profile;
      setHasSaved(true);
      await refresh();
      if (first) setTimeout(() => nav("/"), 1200);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't save.");
    } finally { setBusy(false); }
  };

  const forget = async () => {
    try {
      await api("/api/corrections", { method: "DELETE" });
      setLearned([]); setLearnedTotal(0);
      toast("Deleted what the app learned from your corrections");
    } catch { toast("Couldn't delete — try again", "error"); }
    setForgetting(false);
  };

  const b = targets?.breakdown;
  return (
    <div className="page profile">
      <div className="page-head">
        <div>
          <p className="eyebrow">Profile</p>
          <h1>{hasSaved ? "Your targets" : "Set your daily target"}</h1>
          {!hasSaved && <p className="small muted">Takes 20 seconds. We use it to work out calories and macros — nothing else.</p>}
        </div>
        <button className="btn btn-ghost btn-sm mobile-only" onClick={logout}><LogOut aria-hidden="true" /> Sign out</button>
      </div>

      <div className="profile-grid">
        <form className="panel profile-form" onSubmit={submit}>
          <label className="check-row">
            <input type="checkbox" checked={!enabled} onChange={(e) => set("targets_enabled", !e.target.checked)} name="log_only" />
            <span>I don’t want calorie targets, just logging</span>
          </label>
          {enabled && <>
          <div className="row3">
            <label className="field"><span>Age</span>
              <div className="input-suffix"><input className="input num" type="number" min={13} max={100} value={form.age} onChange={num("age")} name="age" required /><em>yrs</em></div>
            </label>
            <label className="field"><span>Height</span>
              <div className="input-suffix"><input className="input num" type="number" min={120} max={230} step="0.5" value={form.height_cm} onChange={num("height_cm")} name="height" required /><em>cm</em></div>
            </label>
            <label className="field"><span>Weight</span>
              <div className="input-suffix"><input className="input num" type="number" min={30} max={250} step="0.1" value={form.weight_kg} onChange={num("weight_kg")} name="weight" required /><em>kg</em></div>
            </label>
          </div>
          <div className="field"><span id="sex-l">Sex (for the BMR formula)</span>
            <div className="seg block" role="group" aria-labelledby="sex-l">
              {SEXES.map((s) => (
                <button type="button" key={s.key} aria-pressed={form.sex === s.key} onClick={() => set("sex", s.key)}>{s.label}</button>
              ))}
            </div>
            {form.sex === "unspecified" && <p className="xs muted">The formula has one number for men (+5) and one for women (−161). We use the average of the two (−78), so your estimate sits between them.</p>}
          </div>
          <label className="field"><span>Activity</span>
            <select className="select" value={form.activity} name="activity" onChange={(e) => set("activity", e.target.value as P["activity"])}>
              {levels.map((l) => (
                <option key={l.id} value={l.id}>{l.id.replace("_", " ").replace(/^./, (c) => c.toUpperCase())} — {l.label}</option>
              ))}
            </select>
          </label>
          <div className="field"><span id="goal-l">Goal</span>
            <div className="seg block" role="group" aria-labelledby="goal-l">
              {GOALS.map((g) => (
                <button type="button" key={g.key} aria-pressed={form.goal === g.key} disabled={!allowed.includes(g.key)}
                  onClick={() => set("goal", g.key)}>{g.label}</button>
              ))}
            </div>
            {elig?.notices.includes("under_18") && (
              <p className="note-kind" role="note" data-testid="note-under-18">
                Calorie targets are made for adults, so we don’t give them to anyone under 18. Growing bodies need enough energy.
                You can still log what you eat. If you’re thinking about your weight, please talk to a parent or a doctor.
              </p>
            )}
            {elig?.notices.includes("low_bmi") && (
              <p className="note-kind" role="note" data-testid="note-low-bmi">
                Your BMI is {elig.bmi}, which is below the healthy range (18.5), so we don’t offer a weight-loss goal.
                If you’d like help with your weight, a doctor or dietitian is the best person to ask.
              </p>
            )}
          </div>
          </>}
          {error && <div className="alert alert-error" role="alert"><AlertTriangle aria-hidden="true" />{error}</div>}
          <button className="btn btn-primary btn-lg" type="submit" disabled={busy || !valid || !goalOk} data-testid="save-profile">
            {saved ? <><Check aria-hidden="true" /> Saved</> : hasSaved ? "Update targets" : "Save and start logging"}
          </button>
        </form>

        <section className="panel targets" aria-label="Targets" data-testid="targets">
          {targets && b ? (
            <>
              <p className="eyebrow">Daily target</p>
              <p className="target-kcal num"><span data-testid="target-kcal">{kcal(targets.kcal)}</span> <small>kcal</small></p>
              <dl className="target-macros">
                <div className="rm rm-protein"><dt>Protein</dt><dd className="num">{targets.protein} g</dd></div>
                <div className="rm rm-carbs"><dt>Carbs</dt><dd className="num">{targets.carbs} g</dd></div>
                <div className="rm rm-fat"><dt>Fat</dt><dd className="num">{targets.fat} g</dd></div>
                <div className="rm rm-fibre"><dt>Fibre</dt><dd className="num">{targets.fibre} g</dd></div>
              </dl>
              <h3 className="sub">How we got there</h3>
              <ol className="formula">
                <li><span className="step">BMR</span><span>Mifflin–St Jeor<code>{b.bmr_formula}</code></span></li>
                <li><span className="step">TDEE</span><span>BMR × activity factor<code>{b.tdee_formula}</code></span></li>
                <li><span className="step">Goal</span><span>{b.goal_adjustment === 0 ? "No adjustment to maintain weight" : `${b.goal_adjustment > 0 ? "+" : "−"}${Math.abs(b.goal_adjustment)} kcal/day ${b.goal_adjustment < 0 ? "(about 0.5 kg a week)" : "(lean gain)"}`}
                  {b.floored && <em className="xs"> · raised to a safe minimum</em>}
                  <code>= {kcal(targets.kcal)} kcal (rounded)</code></span></li>
                <li><span className="step">Macros</span><span>Protein {b.protein_rule}; fat {b.fat_rule}; carbs {b.carbs_rule}; fibre {b.fibre_rule}.</span></li>
              </ol>
            </>
          ) : !enabled ? (
            <p className="muted">Targets are off. You can log meals and see totals; switch targets on here any time.</p>
          ) : elig && !goalOk ? (
            <p className="muted">No calorie target for this choice. See the note next to the goals.</p>
          ) : (
            <p className="muted">Fill in the form to see your numbers.</p>
          )}
          <p className="disclaimer" data-testid="medical-disclaimer">
            Not medical advice. These are rough estimates for healthy adults. If you’re pregnant, have a medical condition
            or a history of disordered eating, please talk to a professional before following any calorie target.
          </p>
        </section>
      </div>

      <section className="panel learned">
        <div className="panel-head"><h2>Personalisation and privacy</h2></div>
        <p className="small muted">
          When you pick a different dish than our first guess, we keep that photo’s CLIP embedding (512 numbers, not the photo) with the dish you chose.
          Similar photos later lean towards your answer. Only your account uses it. <Link to="/model">More about the model</Link> · <Link to="/privacy">Privacy</Link>
        </p>
        {learned.length > 0 ? (
          <>
            <ul>
              {learned.map((l, i) => (
                <li key={i} className="small"><strong>{l.food}</strong>{l.was_predicted_as && <span className="muted"> (we had guessed {l.was_predicted_as})</span>} <span className="faint num">× {l.count}</span></li>
              ))}
            </ul>
            <button className="btn btn-sm btn-danger" onClick={() => setForgetting(true)}>Delete {learnedTotal} stored corrections</button>
          </>
        ) : <p className="small faint">Nothing stored yet.</p>}
      </section>
      <AccountPanel />
      <ConfirmDialog open={forgetting} title="Delete learned corrections?"
        body="Your future photos will be scored by the base model only. Your diary is not affected."
        confirmLabel="Delete" onConfirm={forget} onCancel={() => setForgetting(false)} />
    </div>
  );
}
