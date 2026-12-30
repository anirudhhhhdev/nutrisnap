export type NutrientKey = "kcal" | "protein" | "carbs" | "fat" | "fibre";
/** Shown without a daily target. */
export type ExtraKey = "sugar" | "satfat";
export type Nutrients = Record<NutrientKey, number> & Partial<Record<ExtraKey, number>>;
/** A value the user didn't give for their own food is null: unknown, never guessed. */
export type MaybeNutrients = { kcal: number } & Record<Exclude<NutrientKey, "kcal">, number | null> & Partial<Record<ExtraKey, number | null>>;
export type Size = "small" | "medium" | "large";
export type MealType = "breakfast" | "lunch" | "snacks" | "dinner";
export type Serving = { label: string; grams: number | null };

export type Food = {
  id: string;
  name: string;
  cuisine: "indian" | "global" | "custom";
  category: string;
  per100g: MaybeNutrients | null;
  per_serving?: MaybeNutrients;
  custom?: boolean;
  servings: Serving[];
  aliases: string[];
  source: string;
  verified?: boolean;
  source_type?: "usda" | "recipe";
  source_id?: string | null;
  source_url?: string | null;
  source_note?: string;
  servings_source?: string;
};

export type Candidate = { food: Food; confidence: number; zero_shot: number };

export type Recognition = {
  photo_id: string | null;
  candidates: Candidate[];
  not_food: boolean;
  food_score: number;
  also_detected: { food: Food; confidence: number; box?: [number, number, number, number] }[];
  personalized: boolean;
  personal_weight: number;
  suggested_meal_type: MealType;
  timing_ms: number;
  decision?: "confident" | "uncertain" | "not_food";
  confidence?: number;
  abstain_below?: number;
  calibrated?: boolean;
  model_version?: string;
  probe_used?: boolean;
  quality_warnings?: string[];
};

export type ModelCard = {
  loaded: boolean;
  error?: string | null;
  name?: string;
  version?: string;
  mode?: string;
  backbone?: { model: string; weights: string; source: string; license: string; runtime: string; embedding_dim: number };
  preprocessing?: string;
  classes?: number;
  zero_shot?: { templates_per_class: number; logit_scale: number };
  probe?: { model: string; trained_at: string; train_size: number; C: number; classes: string[]; synthetic: boolean } | null;
  settings?: { temperature: number; abstain_below: number; not_food_below: number; hybrid_weight: number; calibrated: boolean };
  metrics?: Record<string, unknown> | null;
  evaluated_on?: { "train/val/test": string; sizes: Record<string, number>; ood: string } | null;
  trained_at?: string | null;
  experiment?: string | null;
  limitations?: string[];
};

export type FoodsMeta = {
  total: number; verified: number; indian_total: number; indian_verified: number;
  verified_source: string; from_recipe: number;
  servings_total: number; servings_verified: number;
};

export type Meal = {
  id: string;
  date: string;
  meal_type: MealType;
  food_id: string;
  food_name: string;
  serving_label: string;
  quantity: number;
  size?: Size;
  grams: number | null;
  nutrients: MaybeNutrients;
  photo_id: string | null;
  servings: Serving[];
  nutrition_verified?: boolean;
  custom_food?: Food | null;
  created_at: string;
};

export type DayLog = {
  date: string;
  groups: { meal_type: MealType; totals: Nutrients; items: Meal[] }[];
  totals: Nutrients;
  not_known?: Partial<Record<NutrientKey | ExtraKey, number>>;
};

export type Profile = {
  targets_enabled?: boolean;
  age: number;
  sex: "male" | "female" | "unspecified";
  height_cm: number;
  weight_kg: number;
  activity: "sedentary" | "light" | "moderate" | "active" | "very_active";
  goal: "lose" | "maintain" | "gain";
};

export type Targets = Nutrients & {
  breakdown: {
    bmr: number; activity_factor: number; tdee: number; goal_adjustment: number; floored: boolean;
    bmr_formula: string; tdee_formula: string; protein_rule: string; fat_rule: string; carbs_rule: string; fibre_rule: string;
  };
};

export type Eligibility = {
  allowed_goals: Profile["goal"][];
  notices: ("under_18" | "low_bmi" | "log_only")[];
  bmi: number | null;
};

export type ProfileResp = {
  profile: Profile | null;
  targets: Targets | null;
  eligibility?: Eligibility | null;
  activity_levels: { id: Profile["activity"]; factor: number; label: string }[];
};

export type Trends = {
  start: string;
  end: string;
  days: (Nutrients & { date: string; meals: number })[];
  targets: Nutrients | null;
  averages: Nutrients;
  macro_split: { protein: number; carbs: number; fat: number };
  logged_days: number;
  days_on_target: number;
  streak: number;
  top_foods: { food_id: string; name: string; count: number; kcal: number }[];
  by_meal_type: Partial<Record<MealType, number>>;
};

export type Usual = { serving_label: string; quantity: number; size: Size; times: number };
