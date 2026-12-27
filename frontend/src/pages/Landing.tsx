import { AlertTriangle, ImageUp, Play } from "lucide-react";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import PublicLayout from "../components/PublicLayout";
import { ApiError, upload } from "../lib/api";
import { useAuth } from "../lib/auth";
import { DEMO_EMAIL, DEMO_PASSWORD } from "../lib/demo";
import { prepareImage } from "../lib/image";
import { describeResult, pct } from "../lib/recognition";
import type { Recognition } from "../lib/types";

const STEPS = [
  ["Take a photo", "One dish, from above, in good light works best."],
  ["Check the dish", "The app suggests up to five dishes. If it isn’t sure, it says so and lets you choose."],
  ["Choose the amount", "Pick a katori, plate or piece, and small, medium or large. Or type grams."],
  ["See your day", "Calories, protein, carbs, fat and fibre go into your diary and trends."],
];

export default function Landing() {
  const { login } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const demo = async () => {
    setBusy(true); setError(null);
    try { await login(DEMO_EMAIL, DEMO_PASSWORD); } // App.tsx shows the app once the user is set
    catch (e) { setError(e instanceof ApiError ? e.message : "Couldn't reach the server. Try again."); setBusy(false); }
  };

  return (
    <PublicLayout>
      <section className="hero">
        <div className="hero-text">
          <h1>Photograph your meal. Log what’s in it.</h1>
          <p className="lede">A food diary that knows dosa, dal and biryani as well as pizza.</p>
          <div className="btn-row">
            <button className="btn btn-primary btn-lg" onClick={demo} disabled={busy}>
              {busy ? <span className="spinner" /> : <Play aria-hidden="true" />} Try the demo
            </button>
            <Link className="btn btn-lg" to="/register">Sign up free</Link>
          </div>
          {error && <div className="alert alert-error" role="alert"><AlertTriangle aria-hidden="true" />{error}</div>}
          <p className="honest"><strong>The photo names the dish; you choose the amount.</strong> A photo can’t show how much is on the plate, so we don’t pretend it can.</p>
        </div>
        <figure className="hero-figure">
          <img className="hero-shot" src="/demo.gif" width={360} height={640}
            alt="Screen recording: a photo of poha is recognised, a portion is chosen, and the meal is added to the diary." />
          <figcaption className="muted">
            Poha photo: <a href="https://commons.wikimedia.org/wiki/File:Home_made_poha_served_on_a_steel_bowl_with_a_spoon_placed_on_a_table.jpg" target="_blank" rel="noreferrer">Subhrajyoti07</a>,{" "}
            <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer">CC BY-SA 4.0</a>
          </figcaption>
        </figure>
      </section>

      <GuestTry />

      <section className="how" aria-labelledby="how-h">
        <h2 id="how-h">How it works</h2>
        <ol className="how-steps">
          {STEPS.map(([title, text]) => <li key={title}><h3>{title}</h3><p className="muted">{text}</p></li>)}
        </ol>
      </section>
    </PublicLayout>
  );
}

/** Recognise one photo without an account. The server stores nothing. */
function GuestTry() {
  const input = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [stage, setStage] = useState<"idle" | "uploading" | "recognising" | "done">("idle");
  const [rec, setRec] = useState<Recognition | null>(null);
  const [error, setError] = useState<string | null>(null);

  const run = async (file: File) => {
    setError(null); setRec(null); setStage("uploading");
    if (preview) URL.revokeObjectURL(preview);
    setPreview(URL.createObjectURL(file));
    try {
      const fd = new FormData();
      fd.append("image", await prepareImage(file));
      setRec(await upload<Recognition>("/api/recognize/guest", fd, () => setStage("recognising")));
      setStage("done");
    } catch (e) {
      setStage("idle");
      setError(e instanceof ApiError ? e.message : "Couldn't reach the server. Try again.");
    }
  };
  const state = rec ? describeResult(rec) : null;
  const working = stage === "uploading" || stage === "recognising";

  return (
    <section className="guest" aria-labelledby="guest-h">
      <div>
        <h2 id="guest-h">Try it on your own photo</h2>
        <p className="muted">No account needed. The photo is analysed once and not saved.</p>
        <input ref={input} type="file" accept="image/*" hidden data-testid="guest-input"
          onChange={(e) => { const f = e.target.files?.[0]; if (f) void run(f); e.target.value = ""; }} />
        <button className="btn" onClick={() => input.current?.click()} disabled={working}><ImageUp aria-hidden="true" /> Choose a photo</button>
        {error && <div className="alert alert-error" role="alert"><AlertTriangle aria-hidden="true" />{error}</div>}
      </div>
      {preview && (
        <div className="guest-result">
          <img src={preview} alt="The photo you chose" />
          <div aria-live="polite">
            {working && <p className="stage"><span className="spinner" aria-hidden="true" /> {stage === "uploading" ? "Uploading…" : "Recognising…"}</p>}
            {rec && state && (
              <>
                <p><strong>{state.title}</strong></p>
                <p className="small muted">{state.detail}</p>
                <ul className="guest-list">
                  {rec.candidates.map((c) => <li key={c.food.id}><span>{c.food.name}</span><span className="num muted">{pct(c.confidence)}</span></li>)}
                </ul>
                <p className="small"><Link to="/register">Sign up free</Link> to choose a portion and log it.</p>
              </>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
