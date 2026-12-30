import { EXTRAS, MACROS, fmt, kcal } from "../lib/nutrition";
import type { DayLog, MaybeNutrients, Nutrients } from "../lib/types";

/** Sugar and saturated fat. A value nobody knows is a dash, and a day's total says how many meals it misses. */
export function ExtraNutrients({ n, notKnown }: { n: Partial<MaybeNutrients>; notKnown?: DayLog["not_known"] }) {
  return (
    <dl className="extras small">
      {EXTRAS.map((e) => {
        const v = n[e.key] ?? null;
        const missing = notKnown?.[e.key] ?? 0;
        return (
          <div key={e.key} data-testid={`extra-${e.key}`}>
            <dt>{e.label}</dt>
            <dd className="num">{v === null ? <span title="Not known">–</span> : `${fmt(v)} g`}</dd>
            {missing > 0 && <dd className="xs muted">without {missing} {missing === 1 ? "meal" : "meals"} where it isn’t known</dd>}
          </div>
        );
      })}
    </dl>
  );
}

/** Compact readout for a single food/portion. */
export function NutrientReadout({ n, estimated, range }: { n: MaybeNutrients; estimated?: boolean; range?: [number, number] | null }) {
  return (
    <div className={`readout ${estimated ? "estimated" : ""}`} aria-live="polite">
      <div className="readout-kcal">
        <span className="num big">{estimated && <span className="approx" aria-label="approximately">≈</span>}<span data-testid="portion-kcal">{kcal(n.kcal)}</span></span>
        <span className="muted">kcal</span>
        {range && <span className="xs muted num" data-testid="kcal-range">≈ {kcal(range[0])}–{kcal(range[1])} kcal</span>}
      </div>
      <dl className="readout-macros">
        {MACROS.map((m) => (
          <div key={m.key} className={`rm rm-${m.key}`}>
            <dt>{m.label}</dt>
            <dd className="num">{n[m.key] === null ? <span title="Not known">–</span> : <>{fmt(n[m.key])}<small> g</small></>}</dd>
          </div>
        ))}
      </dl>
      <ExtraNutrients n={n} />
    </div>
  );
}

/** Progress bars against targets. */
export function MacroBars({ totals, targets, compact }: { totals: Nutrients; targets: Nutrients | null; compact?: boolean }) {
  return (
    <div className={`mbars ${compact ? "compact" : ""}`}>
      {MACROS.map((m) => {
        const t = targets?.[m.key] ?? 0;
        const pct = t ? Math.min(100, (totals[m.key] / t) * 100) : 0;
        const over = t > 0 && totals[m.key] > t * 1.05 && m.key !== "fibre" && m.key !== "protein";
        return (
          <div className="mbar" key={m.key}>
            <div className="mbar-head">
              <span className={`dot dot-${m.key}`} />
              <span className="mbar-label">{m.label}</span>
              <span className={`num mbar-val ${over ? "is-over" : ""}`}>
                {fmt(totals[m.key], 0)}{t ? <span className="faint"> / {t} g</span> : " g"}
              </span>
            </div>
            <div className="track" role="progressbar" aria-label={m.label} aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
              <div className={`fill fill-${m.key} ${over ? "over" : ""}`} style={{ width: `${pct}%` }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function KcalRing({ value, target, size = 148 }: { value: number; target: number | null; size?: number }) {
  const stroke = 11;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const pct = target ? Math.min(1, value / target) : 0;
  const over = target ? value > target : false;
  const left = target ? Math.round(target - value) : null;
  return (
    <div className="ring" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--surface-2)" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={over ? "var(--over)" : "var(--kcal)"} strokeWidth={stroke}
          strokeDasharray={`${c * pct} ${c}`} strokeLinecap="butt" transform={`rotate(-90 ${size / 2} ${size / 2})`} />
      </svg>
      <div className="ring-center">
        <span className="num ring-value" data-testid="day-kcal">{kcal(value)}</span>
        <span className="xs faint">{target ? `of ${kcal(target)} kcal` : "kcal"}</span>
        {left !== null && (
          <span className={`xs ring-left ${over ? "over" : ""}`}>{over ? `${kcal(-left)} over` : `${kcal(left)} left`}</span>
        )}
      </div>
    </div>
  );
}
