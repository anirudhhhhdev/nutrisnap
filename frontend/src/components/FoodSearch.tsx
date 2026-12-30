import { Search } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { api } from "../lib/api";
import { kcal } from "../lib/nutrition";
import type { Food } from "../lib/types";

export default function FoodSearch({ onPick, placeholder = "Search foods — dal, dosa, pizza…", autoFocus, onCreate }: {
  onPick: (f: Food) => void; placeholder?: string; autoFocus?: boolean; onCreate?: (name: string) => void;
}) {
  const [q, setQ] = useState("");
  const [mine, setMine] = useState<Food[]>([]);
  const [found, setItems] = useState<Food[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [loading, setLoading] = useState(false);
  const listId = useId();
  useEffect(() => { api<{ items: Food[] }>("/api/custom-foods").then((r) => setMine(r.items ?? [])).catch(() => undefined); }, []);
  const term = q.trim().toLowerCase();
  const items = term ? [...mine.filter((f) => f.name.toLowerCase().includes(term)), ...found] : [];
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const term = q.trim();
    if (!term) return;
    const ctrl = new AbortController();
    const t = setTimeout(() => {
      api<{ items: Food[] }>(`/api/foods?limit=8&q=${encodeURIComponent(term)}`, { signal: ctrl.signal })
        .then((r) => { setItems(r.items); setActive(0); })
        .catch(() => undefined)
        .finally(() => setLoading(false));
    }, 160);
    return () => { clearTimeout(t); ctrl.abort(); };
  }, [q]);

  useEffect(() => {
    const close = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const create = () => { setOpen(false); onCreate?.(q.trim()); setQ(""); };
  const pick = (f: Food) => { onPick(f); setQ(""); setOpen(false); };

  return (
    <div className="search" ref={box}>
      <Search className="search-icon" aria-hidden="true" />
      <input
        className="input search-input" type="search" value={q} placeholder={placeholder} autoFocus={autoFocus}
        role="combobox" aria-expanded={open && items.length > 0} aria-controls={listId} aria-autocomplete="list"
        aria-label="Search foods"
        onChange={(e) => { setQ(e.target.value); setOpen(true); setActive(0); setLoading(!!e.target.value.trim()); }}
        onFocus={() => setOpen(true)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(items.length - 1, a + 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
          else if (e.key === "Enter" && items[active]) { e.preventDefault(); pick(items[active]); }
          else if (e.key === "Escape") setOpen(false);
        }}
      />
      {open && q.trim() && (
        <ul className="search-list" id={listId} role="listbox">
          {items.map((f, i) => (
            <li key={f.id} role="option" aria-selected={i === active}
              className={i === active ? "active" : ""} onMouseEnter={() => setActive(i)}
              onMouseDown={(e) => { e.preventDefault(); pick(f); }}>
              <span>{f.name}</span>
              <span className="faint xs num">{f.custom ? `${kcal(f.per_serving!.kcal)} kcal / ${f.servings[0].label} · yours` : `${f.verified ? "" : "≈ "}${kcal(f.per100g!.kcal)} kcal / 100 g · ${f.verified ? "USDA" : f.source_type === "recipe" ? "recipe" : "estimate"}`}</span>
            </li>
          ))}
          {!loading && items.length === 0 && <li className="search-empty" role="presentation">No match for “{q}”. Try a simpler name.</li>}
          {onCreate && <li className="search-create" role="presentation"><button type="button" className="linklike" onMouseDown={(e) => { e.preventDefault(); create(); }} onClick={create}>Add “{q.trim()}” with my own calories</button></li>}
        </ul>
      )}
    </div>
  );
}
