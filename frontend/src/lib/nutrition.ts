import type { ExtraKey, Food, MaybeNutrients, MealType, NutrientKey, Size } from "./types";

export const MACROS: { key: Exclude<NutrientKey, "kcal">; label: string; unit: string }[] = [
  { key: "protein", label: "Protein", unit: "g" },
  { key: "carbs", label: "Carbs", unit: "g" },
  { key: "fat", label: "Fat", unit: "g" },
  { key: "fibre", label: "Fibre", unit: "g" },
];

export const EXTRAS: { key: ExtraKey; label: string }[] = [
  { key: "sugar", label: "Sugar" },
  { key: "satfat", label: "Saturated fat" },
];

export const MEAL_TYPES: { key: MealType; label: string }[] = [
  { key: "breakfast", label: "Breakfast" },
  { key: "lunch", label: "Lunch" },
  { key: "snacks", label: "Snacks" },
  { key: "dinner", label: "Dinner" },
];

/** Rule of thumb, same as the backend: small is 25% lighter, large is 25% heavier. */
export const SIZE_FACTOR: Record<Size, number> = { small: 0.75, medium: 1, large: 1.25 };
export type Portion = { serving: string; qty: number; size: Size };

const r1 = (v: number) => Math.round(v * 10) / 10;

/** Weight of a portion; null when the user doesn't know the weight of their own food. */
export function gramsFor(food: Food, p: Portion): number | null {
  if (p.serving === "gram") return r1(p.qty);
  const g = food.servings.find((x) => x.label === p.serving)?.grams;
  return g == null ? null : r1(g * p.qty * SIZE_FACTOR[p.size]);
}

export function nutrientsFor(food: Food, p: Portion): MaybeNutrients {
  const own = food.custom && p.serving !== "gram";
  const base = own ? food.per_serving! : food.per100g!;
  const f = own ? p.qty * SIZE_FACTOR[p.size] : (gramsFor(food, p) ?? 0) / 100;
  const v = (x: number | null | undefined) => (x == null ? null : r1(x * f));
  return { kcal: v(base.kcal)!, protein: v(base.protein), carbs: v(base.carbs), fat: v(base.fat), fibre: v(base.fibre),
    sugar: v(base.sugar), satfat: v(base.satfat) };
}

/** Calories if the portion is 25% lighter or heavier than listed. Serving weights are estimates, so we
 *  show this range; none when the food was weighed or the user typed the calories. */
export function kcalRange(food: Food, p: Portion): [number, number] | null {
  if (p.serving === "gram" || food.custom) return null;
  const k = nutrientsFor(food, p).kcal;
  const ten = (v: number) => Math.round(v / 10) * 10;
  return k < 20 ? null : [ten(k * 0.75), ten(k * 1.25)];
}

export function mealTypeForHour(h: number): MealType {
  if (h >= 5 && h < 11) return "breakfast";
  if (h >= 11 && h < 16) return "lunch";
  if (h >= 16 && h < 19) return "snacks";
  return "dinner";
}

export const servingText = (label: string) => (label === "gram" ? "grams" : label);

export function portionText(label: string, qty: number, grams: number | null, size: Size = "medium") {
  if (label === "gram") return `${fmt(grams)} g`;
  const q = qty === 1 ? "" : `${fmt(qty)} × `;
  return `${q}${label}${size === "medium" ? "" : ` (${size})`}${grams === null ? "" : ` · ${fmt(grams)} g`}`;
}

export const fmt = (n: number | null, digits = 1) => {
  if (n === null) return "–";
  const r = Math.round(n * 10 ** digits) / 10 ** digits;
  return Number.isInteger(r) ? String(r) : r.toFixed(digits);
};
export const kcal = (n: number) => Math.round(n).toLocaleString("en-IN");
