import { AlertTriangle } from "lucide-react";
import { useState } from "react";
import { api, ApiError } from "../lib/api";
import type { Food } from "../lib/types";

const OPTIONAL = [["protein", "Protein"], ["carbs", "Carbs"], ["fat", "Fat"], ["fibre", "Fibre"], ["sugar", "Sugar"], ["satfat", "Saturated fat"]] as const;

/** A food that isn't in the list, with calories the user types in. Blank fields are saved as unknown. */
export default function CustomFoodForm({ name: initial, onSaved, onCancel }: { name: string; onSaved: (f: Food) => void; onCancel: () => void }) {
  const [v, setV] = useState<Record<string, string>>({ name: initial, serving_label: "1 serving" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => setV((o) => ({ ...o, [k]: e.target.value }));
  const num = (k: string) => (v[k]?.trim() ? Number(v[k]) : null);

  const save = async () => {
    if (!v.name.trim() || num("kcal") === null || !Number.isFinite(num("kcal"))) { setError("Give it a name and the calories in one serving."); return; }
    setBusy(true); setError(null);
    try {
      onSaved(await api<Food>("/api/custom-foods", {
        method: "POST",
        json: { name: v.name, serving_label: v.serving_label, kcal: num("kcal"), grams: num("grams"), ...Object.fromEntries(OPTIONAL.map(([k]) => [k, num(k)])) },
      }));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't save. Try again.");
      setBusy(false);
    }
  };

  return (
    <fieldset className="custom-food" onKeyDown={(e) => { if (e.key === "Enter" && (e.target as HTMLElement).tagName === "INPUT") { e.preventDefault(); void save(); } }}>
      <legend>Add your own food</legend>
      <label className="field"><span>Name</span><input className="input" value={v.name} onChange={set("name")} maxLength={60} autoFocus /></label>
      <div className="row3">
        <label className="field"><span>One serving is</span><input className="input" value={v.serving_label} onChange={set("serving_label")} maxLength={40} /></label>
        <label className="field"><span>Calories (kcal)</span><input className="input num" type="number" min={0} max={5000} value={v.kcal ?? ""} onChange={set("kcal")} /></label>
        <label className="field"><span>Weight (g), optional</span><input className="input num" type="number" min={0} max={3000} value={v.grams ?? ""} onChange={set("grams")} /></label>
      </div>
      <div className="row4">
        {OPTIONAL.map(([k, label]) => (
          <label className="field" key={k}><span>{label} (g)</span><input className="input num" type="number" min={0} value={v[k] ?? ""} onChange={set(k)} /></label>
        ))}
      </div>
      <p className="xs muted">Copy the numbers from the packet or a recipe. Leave a box empty if you don’t know; we won’t guess it.</p>
      {error && <div className="alert alert-error" role="alert"><AlertTriangle aria-hidden="true" />{error}</div>}
      <div className="btn-row">
        <button type="button" className="btn btn-sm" onClick={onCancel}>Cancel</button>
        <button type="button" className="btn btn-sm btn-primary" onClick={save} disabled={busy}>Save food</button>
      </div>
    </fieldset>
  );
}
