import { BadgeCheck, CircleDashed, PenLine } from "lucide-react";
import type { Food } from "../lib/types";

/** Shows where a food's nutrition numbers come from. Values that were not copied from a record must look different. */
export default function NutritionSource({ food, compact }: { food: Pick<Food, "custom" | "verified" | "source" | "source_id" | "source_url" | "source_note" | "source_type">; compact?: boolean }) {
  if (food.verified) {
    const id = food.source_id?.replace("fdc:", "") ?? "";
    return (
      <span className="src src-verified" data-testid="nutrition-source">
        <BadgeCheck aria-hidden="true" />
        <span>
          USDA verified{!compact && <> · <a href={food.source_url ?? "#"} target="_blank" rel="noreferrer">FDC {id}</a></>}
          {!compact && food.source_note && <span className="faint"> · {food.source_note}</span>}
        </span>
      </span>
    );
  }
  if (food.custom) return <span className="src src-own" data-testid="nutrition-source"><PenLine aria-hidden="true" /><span>Your own numbers</span></span>;
  const recipe = food.source_type === "recipe";
  return (
    <span className="src src-estimate" data-testid="nutrition-source" title={food.source}>
      <CircleDashed aria-hidden="true" />
      <span>
        {recipe ? "Calculated from a recipe" : "Estimate — unverified"}
        {!compact && recipe && <span className="faint"> · USDA values for each ingredient: {food.source_note}</span>}
      </span>
    </span>
  );
}
