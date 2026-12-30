import type { Portion } from "./nutrition";
import type { Food } from "./types";

export const defaultQty = (label: string) => (label === "gram" ? 100 : 1);
export const defaultPortion = (food: Food): Portion => {
  const serving = food.servings[0].label;
  return { serving, qty: defaultQty(serving), size: "medium" };
};

/** Everyday things to compare a serving with. The gram weights next to them are estimates. */
const UNITS: { match: RegExp; shape: "bowl" | "plate" | "glass" | "spoon" | "piece"; hint: string }[] = [
  { match: /katori/i, shape: "bowl", hint: "A katori is the small steel bowl used for dal or curd." },
  { match: /bowl/i, shape: "bowl", hint: "A bowl here is a soup or cereal bowl, bigger than a katori." },
  { match: /plate/i, shape: "plate", hint: "One plate is one person’s normal helping." },
  { match: /glass|cup|tumbler/i, shape: "glass", hint: "Filled to the usual level, not to the brim." },
  { match: /tbsp|spoon/i, shape: "spoon", hint: "One level tablespoon." },
  { match: /./, shape: "piece", hint: "One ordinary piece. Pick Small or Large if yours looks different." },
];
export const unitFor = (label: string) => UNITS.find((u) => u.match.test(label))!;
