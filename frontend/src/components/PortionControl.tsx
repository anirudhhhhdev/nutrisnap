import { Minus, Plus } from "lucide-react";
import { servingText, type Portion } from "../lib/nutrition";
import { defaultQty, unitFor } from "../lib/portion";
import type { Food, Size, Usual } from "../lib/types";

type Props = {
  food: Food;
  portion: Portion;
  onChange: (p: Portion) => void;
  usual?: Usual | null;
  idPrefix?: string;
};

const SIZES: { key: Size; label: string }[] = [
  { key: "small", label: "Small" }, { key: "medium", label: "Medium" }, { key: "large", label: "Large" },
];

function UnitIcon({ shape, size }: { shape: string; size: Size }) {
  const px = { small: 26, medium: 34, large: 42 }[size];
  return (
    <svg width={px} height={px} viewBox="0 0 40 40" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round">
      {shape === "bowl" && <><path d="M5 16h30c0 10-6 17-15 17S5 26 5 16Z" /><path d="M9 16c2-5 20-5 22 0" /></>}
      {shape === "plate" && <><ellipse cx="20" cy="22" rx="17" ry="10" /><ellipse cx="20" cy="21" rx="10" ry="5" /></>}
      {shape === "glass" && <><path d="M11 6h18l-3 28H14L11 6Z" /><path d="M12 14h16" /></>}
      {shape === "spoon" && <><ellipse cx="13" cy="13" rx="8" ry="6" transform="rotate(45 13 13)" /><path d="m19 19 15 15" /></>}
      {shape === "piece" && <circle cx="20" cy="20" r="14" />}
    </svg>
  );
}

const isUsual = (p: Portion, u: Usual) => p.serving === u.serving_label && p.qty === u.quantity && p.size === u.size;

export default function PortionControl({ food, portion, onChange, usual, idPrefix = "p" }: Props) {
  const { serving, qty, size } = portion;
  const isGram = serving === "gram";
  const step = isGram ? 10 : 0.5;
  const min = isGram ? 5 : 0.5;
  const set = (q: number) => onChange({ ...portion, qty: Math.max(min, Math.round(q * 100) / 100) });
  const unit = unitFor(serving);
  return (
    <div className="portion-wrap">
      {usual && !isUsual(portion, usual) && (
        <button type="button" className="chip usual" onClick={() => onChange({ serving: usual.serving_label, qty: usual.quantity, size: usual.size })}>
          Your usual: {usual.quantity} {usual.serving_label === "gram" ? "g" : `× ${usual.serving_label}`}{usual.size !== "medium" && ` (${usual.size})`}
        </button>
      )}
      <div className="portion">
        <label className="field portion-serving" htmlFor={`${idPrefix}-serving`}>
          <span>Serving</span>
          <select id={`${idPrefix}-serving`} className="select" value={serving}
            onChange={(e) => onChange({ serving: e.target.value, qty: defaultQty(e.target.value), size: "medium" })}>
            {food.servings.map((s) => (
              <option key={s.label} value={s.label}>
                {s.label === "gram" ? "grams (weighed)" : s.grams === null ? s.label : `${s.label} (about ${s.grams} g)`}
              </option>
            ))}
          </select>
        </label>
        <div className="field">
          <span id={`${idPrefix}-qty-label`}>{isGram ? "Grams" : "How many"}</span>
          <div className="stepper" role="group" aria-labelledby={`${idPrefix}-qty-label`}>
            <button type="button" className="btn icon-btn" aria-label="Less" onClick={() => set(qty - step)} disabled={qty <= min}>
              <Minus aria-hidden="true" />
            </button>
            <input className="input num" inputMode="decimal" aria-label={`Quantity in ${servingText(serving)}`}
              value={qty} data-testid="qty"
              onChange={(e) => {
                const v = parseFloat(e.target.value);
                if (!Number.isNaN(v) && v > 0 && v <= (isGram ? 2000 : 100)) onChange({ ...portion, qty: v });
              }} />
            <button type="button" className="btn icon-btn" aria-label="More" onClick={() => set(qty + step)}>
              <Plus aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
      {!isGram && !food.custom && (
        <div className="sizes">
          <div className="size-seg" role="group" aria-label="Small, medium or large">
            {SIZES.map((s) => (
              <button key={s.key} type="button" aria-pressed={size === s.key} onClick={() => onChange({ ...portion, size: s.key })}>
                <UnitIcon shape={unit.shape} size={s.key} />{s.label}
              </button>
            ))}
          </div>
          <p className="xs muted">{unit.hint}</p>
        </div>
      )}
    </div>
  );
}
