"""Recipe schemas."""

from typing import List, Optional
from uuid import UUID
from decimal import Decimal

from pydantic import BaseModel, Field


class RecipeIngredientBase(BaseModel):
    ingredient_name: str = Field(max_length=200)
    quantity: Optional[Decimal] = None
    unit: Optional[str] = Field(default=None, max_length=40)
    notes: Optional[str] = None
    sort_order: int = 0


class RecipeIngredientCreate(RecipeIngredientBase):
    pass


class RecipeIngredientOut(RecipeIngredientBase):
    id: str
    recipe_id: str

    class Config:
        from_attributes = True


class RecipeStepBase(BaseModel):
    step_number: int
    instruction: str
    duration_mins: Optional[int] = None


class RecipeStepCreate(RecipeStepBase):
    pass


class RecipeStepOut(RecipeStepBase):
    id: str
    recipe_id: str

    class Config:
        from_attributes = True


class RecipeBase(BaseModel):
    title: str = Field(max_length=255)
    description: Optional[str] = None
    cuisine_type: Optional[str] = None
    diet_type: Optional[str] = None
    difficulty: str = Field(default="medium", max_length=40)
    prep_time_mins: int = Field(default=0, ge=0)
    cook_time_mins: int = Field(default=0, ge=0)
    servings: int = Field(default=1, ge=1)
    equipment: Optional[str] = None
    is_published: bool = False


class RecipeCreate(RecipeBase):
    ingredients: List[RecipeIngredientCreate] = []
    steps: List[RecipeStepCreate] = []


class RecipeUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = None
    cuisine_type: Optional[str] = None
    diet_type: Optional[str] = None
    difficulty: Optional[str] = None
    prep_time_mins: Optional[int] = None
    cook_time_mins: Optional[int] = None
    servings: Optional[int] = None
    equipment: Optional[str] = None
    is_published: Optional[bool] = None


class RecipeOut(BaseModel):
    id: str
    recipe_id: str
    author_id: str
    title: str
    description: Optional[str]
    cuisine_type: Optional[str]
    diet_type: Optional[str]
    difficulty: str
    prep_time_mins: int
    cook_time_mins: int
    servings: int
    equipment: Optional[str]
    is_published: bool
    is_ai_generated: bool
    likes_count: int
    saves_count: int
    views_count: int
    average_rating: float
    created_at: str
    updated_at: str
    ingredients: List[RecipeIngredientOut] = []
    steps: List[RecipeStepOut] = []
    is_liked: bool = False
    is_saved: bool = False
    is_owner: bool = False
    parent_recipe_id: Optional[str] = None

    class Config:
        from_attributes = True


class RecipeReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: Optional[str] = None


class RecipeReviewOut(BaseModel):
    id: str
    user_id: str
    rating: int
    comment: Optional[str]
    created_at: str

    class Config:
        from_attributes = True


class RecipeCollectionBase(BaseModel):
    name: str = Field(max_length=200)
    is_public: bool = True


class RecipeCollectionCreate(RecipeCollectionBase):
    pass


class RecipeCollectionOut(BaseModel):
    id: str
    user_id: str
    name: str
    is_public: bool
    created_at: str

    class Config:
        from_attributes = True
