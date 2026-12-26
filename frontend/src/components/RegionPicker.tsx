import { useRef, useState } from "react";
import { bigEnough, boxFrom, type Box } from "../lib/image";

type Suggestion = { name: string; box: Box };
type Props = { src: string; suggestions: Suggestion[]; onPick: (b: Box) => void; onCancel: () => void };

const PARTS: { label: string; box: Box }[] = [
  { label: "Top left", box: [0, 0, 0.5, 0.5] }, { label: "Top right", box: [0.5, 0, 1, 0.5] },
  { label: "Bottom left", box: [0, 0.5, 0.5, 1] }, { label: "Bottom right", box: [0.5, 0.5, 1, 1] },
  { label: "Middle", box: [0.25, 0.25, 0.75, 0.75] },
];
const css = ([x0, y0, x1, y1]: Box) => ({ left: `${x0 * 100}%`, top: `${y0 * 100}%`, width: `${(x1 - x0) * 100}%`, height: `${(y1 - y0) * 100}%` });

/** Choose one dish on a plate with several: drag a box around it, or use a button (works from the keyboard). */
export default function RegionPicker({ src, suggestions, onPick, onCancel }: Props) {
  const area = useRef<HTMLDivElement>(null);
  const start = useRef<[number, number] | null>(null);
  const [box, setBox] = useState<Box | null>(null);

  const at = (e: React.PointerEvent): [number, number] => {
    const r = area.current!.getBoundingClientRect();
    return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height];
  };

  return (
    <div className="region" data-testid="region-picker">
      <p className="small"><strong>Drag a box around the next dish.</strong> We’ll look at just that part.</p>
      <div className="region-area" ref={area}
        onPointerDown={(e) => { e.preventDefault(); e.currentTarget.setPointerCapture(e.pointerId); start.current = at(e); setBox(null); }}
        onPointerMove={(e) => { if (start.current) setBox(boxFrom(...start.current, ...at(e))); }}
        onPointerUp={() => { start.current = null; setBox((b) => (b && bigEnough(b) ? b : null)); }}
        onPointerCancel={() => { start.current = null; setBox(null); }}>
        <img src={src} alt="Your meal. Drag to select one dish." draggable={false} />
        {box && <span className="region-box" style={css(box)} />}
      </div>
      <div className="chips" role="group" aria-label="Or pick a part of the photo">
        {suggestions.map((s) => (
          <button key={s.name} type="button" className="chip chip-suggest" aria-pressed={box === s.box} onClick={() => setBox(s.box)}>Maybe {s.name}</button>
        ))}
        {PARTS.map((p) => (
          <button key={p.label} type="button" className="chip" aria-pressed={box === p.box} onClick={() => setBox(p.box)}>{p.label}</button>
        ))}
      </div>
      <div className="btn-row">
        <button type="button" className="btn btn-sm" onClick={onCancel}>Cancel</button>
        <button type="button" className="btn btn-sm btn-primary" disabled={!box} onClick={() => box && onPick(box)}>Recognise this part</button>
      </div>
    </div>
  );
}
