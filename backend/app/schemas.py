from datetime import date as Date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

MealType = Literal["breakfast", "lunch", "snacks", "dinner"]
Sex = Literal["male", "female", "unspecified"]  # unspecified = "prefer not to say"
Activity = Literal["sedentary", "light", "moderate", "active", "very_active"]
Size = Literal["small", "medium", "large"]
Goal = Literal["lose", "maintain", "gain"]


class ProfileIn(BaseModel):
    """targets_enabled=False means "just logging": no body data needed and no calorie targets."""
    targets_enabled: bool = True
    age: int | None = Field(default=None, ge=13, le=100)
    sex: Sex | None = None
    height_cm: float | None = Field(default=None, ge=120, le=230)
    weight_kg: float | None = Field(default=None, ge=30, le=250)
    activity: Activity | None = None
    goal: Goal | None = None

    @model_validator(mode="after")
    def complete_when_targets_on(self):
        if self.targets_enabled:
            missing = [k for k in ("age", "sex", "height_cm", "weight_kg", "activity", "goal") if getattr(self, k) is None]
            if missing:
                raise ValueError(f"To calculate targets we need: {', '.join(missing)}")
        return self


class MealIn(BaseModel):
    food_id: str = Field(min_length=1, max_length=60)
    date: Date
    meal_type: MealType
    serving_label: str = Field(min_length=1, max_length=40)
    quantity: float = Field(gt=0, le=2000)
    size: Size = "medium"
    photo_id: str | None = Field(default=None, max_length=40)


class MealPatch(BaseModel):
    food_id: str | None = Field(default=None, min_length=1, max_length=60)
    meal_type: MealType | None = None
    serving_label: str | None = Field(default=None, min_length=1, max_length=40)
    quantity: float | None = Field(default=None, gt=0, le=2000)
    size: Size | None = None
    date: Date | None = None
