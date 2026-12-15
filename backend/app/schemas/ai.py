"""AI Kitchen schemas."""

from typing import List, Optional
from uuid import UUID
from decimal import Decimal

from pydantic import BaseModel, Field


class AIRecipeGenerateRequest(BaseModel):
    ingredients: List[str] = Field(default_factory=list)
    cuisine_preference: Optional[str] = None
    dish_type: Optional[str] = None
    taste_preference: Optional[str] = None
    diet_preference: Optional[str] = None
    servings: int = Field(default=2, ge=1)
    preparation_time_mins: Optional[int] = None
    cooking_time_mins: Optional[int] = None
    cooking_equipment: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    excluded_ingredients: List[str] = Field(default_factory=list)
    difficulty_level: Optional[str] = None


class IngredientOut(BaseModel):
    name: str
    quantity: Optional[Decimal] = None
    unit: Optional[str] = None


class AIRecipeGenerateResponse(BaseModel):
    is_ai_generated: bool
    title: str
    description: Optional[str]
    ingredients: List[IngredientOut]
    instructions: List[str]
    preparation_time_mins: int
    cooking_time_mins: int
    servings: int
    equipment: Optional[str]
    substitutions: Optional[str]
    nutrition_estimates: Optional[str]
    allergen_warnings: List[str] = []
    difficulty: str
    request_id: Optional[UUID] = None


class AIRecipeCustomizeRequest(BaseModel):
    recipe_id: UUID
    adjustments: str


class AITranslateRequest(BaseModel):
    recipe: dict
    target_language: str


class AIHistoryItem(BaseModel):
    id: str
    title: str
    description: Optional[str]
    is_saved: bool
    created_at: str


class AIUsageOut(BaseModel):
    date: str
    request_count: int
    tokens_used: int


class AIQuotaOut(BaseModel):
    provider: str
    monthly_limit: int
    used_this_month: int
    remaining: int
