import { describe, expect, it } from "vitest";
import { food } from "../test/fixtures";
import { gramsFor, kcalRange, nutrientsFor, portionText, type Portion } from "./nutrition";

const p = (over: Partial<Portion> = {}): Portion => ({ serving: "1 idli", qty: 2, size: "medium", ...over });
const own = food({
  custom: true, per100g: null, per_serving: { kcal: 130, protein: 5, carbs: null, fat: null, fibre: null },
  servings: [{ label: "1 katori", grams: null }],
});

describe("portions", () => {
  it("applies the size to grams and nutrients", () => {
    expect(gramsFor(food(), p())).toBe(80);
    expect(gramsFor(food(), p({ size: "small" }))).toBe(60);
    expect(nutrientsFor(food(), p({ size: "large" })).kcal).toBe(128);
  });
  it("shows a range for estimated servings, not for weighed food", () => {
    expect(kcalRange(food(), p())).toEqual([80, 130]);
    expect(kcalRange(food(), p({ serving: "gram", qty: 100 }))).toBeNull();
  });
  it("keeps unknown values unknown for the user's own food", () => {
    const q = p({ serving: "1 katori" });
    expect(nutrientsFor(own, q)).toEqual({ kcal: 260, protein: 10, carbs: null, fat: null, fibre: null, sugar: null, satfat: null });
    expect(gramsFor(own, q)).toBeNull();
    expect(portionText("1 katori", 2, null)).toBe("2 × 1 katori");
  });
});
