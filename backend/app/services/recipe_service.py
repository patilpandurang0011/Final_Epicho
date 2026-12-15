"""Recipe service."""

from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.recipe import (
    Recipe,
    RecipeCollection,
    RecipeIngredient,
    RecipeReview,
    RecipeStep,
)
from app.models.user import User
from app.schemas.recipe import RecipeCollectionCreate, RecipeCreate, RecipeUpdate


def _set_ingredients(db: Session, recipe: Recipe, ingredients):
    for ing in ingredients:
        db.add(RecipeIngredient(
            recipe_id=recipe.id,
            ingredient_name=ing.ingredient_name,
            quantity=ing.quantity,
            unit=ing.unit,
            notes=ing.notes,
            sort_order=ing.sort_order,
        ))


def _set_steps(db: Session, recipe: Recipe, steps):
    for step in steps:
        db.add(RecipeStep(
            recipe_id=recipe.id,
            step_number=step.step_number,
            instruction=step.instruction,
            duration_mins=step.duration_mins,
        ))


def create_recipe(db: Session, author: User, data: RecipeCreate) -> Recipe:
    recipe = Recipe(
        author_id=author.id,
        title=data.title,
        description=data.description,
        cuisine_type=data.cuisine_type,
        diet_type=data.diet_type,
        difficulty=data.difficulty,
        prep_time_mins=data.prep_time_mins,
        cook_time_mins=data.cook_time_mins,
        servings=data.servings,
        equipment=data.equipment,
        is_published=data.is_published,
    )
    db.add(recipe)
    db.flush()
    _set_ingredients(db, recipe, data.ingredients)
    _set_steps(db, recipe, data.steps)
    db.commit()
    db.refresh(recipe)
    return recipe


def get_recipe(db: Session, recipe_id: UUID) -> Optional[Recipe]:
    return db.query(Recipe).filter(Recipe.id == recipe_id, Recipe.is_deleted == False).first()  # noqa: E712


def list_recipes(db: Session, skip: int = 0, limit: int = 20, published_only: bool = True):
    q = db.query(Recipe)
    if published_only:
        q = q.filter(Recipe.is_published == True, Recipe.is_deleted == False)  # noqa: E712
    else:
        q = q.filter(Recipe.is_deleted == False)
    return q.order_by(Recipe.created_at.desc()).offset(skip).limit(limit).all()


def update_recipe(db: Session, recipe: Recipe, data: RecipeUpdate) -> Recipe:
    for field, value in data.model_dump(exclude_unset=True).items():
        if field in ("ingredients", "steps"):
            continue
        setattr(recipe, field, value)
    db.commit()
    db.refresh(recipe)
    return recipe


def delete_recipe(db: Session, recipe: Recipe) -> None:
    db.delete(recipe)
    db.commit()


def toggle_recipe_like(db: Session, user: User, recipe_id: UUID) -> bool:
    from app.models.social import Like
    existing = db.query(Like).filter(Like.user_id == user.id, Like.recipe_id == recipe_id).first()
    recipe = db.query(Recipe).filter(Recipe.id == recipe_id).first()
    if existing:
        db.delete(existing)
        if recipe: recipe.likes_count = max(0, recipe.likes_count - 1)
        db.commit()
        return False
    db.add(Like(user_id=user.id, recipe_id=recipe_id))
    if recipe: recipe.likes_count += 1
    db.commit()
    return True


def create_review(db: Session, user: User, recipe_id: UUID, rating: int, comment: Optional[str]) -> RecipeReview:
    existing = db.query(RecipeReview).filter(RecipeReview.recipe_id == recipe_id, RecipeReview.user_id == user.id).first()
    if existing:
        existing.rating = rating
        existing.comment = comment
        db.commit()
        db.refresh(existing)
        return existing
    review = RecipeReview(recipe_id=recipe_id, user_id=user.id, rating=rating, comment=comment)
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


def create_collection(db: Session, user: User, data: RecipeCollectionCreate) -> RecipeCollection:
    collection = RecipeCollection(user_id=user.id, name=data.name, is_public=data.is_public)
    db.add(collection)
    db.commit()
    db.refresh(collection)
    return collection


def remix_recipe(db: Session, user: User, parent_recipe_id: UUID, twist_notes: str) -> Recipe:
    parent = db.query(Recipe).filter(Recipe.id == parent_recipe_id, Recipe.is_deleted == False).first()  # noqa: E712
    if not parent:
        raise HTTPException(status_code=404, detail="Parent recipe not found")
    
    # Create new recipe based on parent
    recipe = Recipe(
        author_id=user.id,
        title=f"{parent.title} (Remix)",
        description=parent.description,
        cuisine_type=parent.cuisine_type,
        diet_type=parent.diet_type,
        difficulty=parent.difficulty,
        prep_time_mins=parent.prep_time_mins,
        cook_time_mins=parent.cook_time_mins,
        servings=parent.servings,
        equipment=parent.equipment,
        is_published=False,
        parent_recipe_id=parent_recipe_id,
    )
    db.add(recipe)
    db.flush()
    
    # Copy ingredients
    for ing in parent.ingredients:
        db.add(RecipeIngredient(
            recipe_id=recipe.id,
            ingredient_name=ing.ingredient_name,
            quantity=ing.quantity,
            unit=ing.unit,
            notes=ing.notes,
            sort_order=ing.sort_order,
        ))
    
    # Copy steps
    for step in parent.steps:
        db.add(RecipeStep(
            recipe_id=recipe.id,
            step_number=step.step_number,
            instruction=step.instruction,
            duration_mins=step.duration_mins,
        ))
    
    # Create remix record
    from app.models.recipe import RecipeRemix
    remix = RecipeRemix(
        parent_recipe_id=parent_recipe_id,
        remixed_by=user.id,
        twist_notes=twist_notes,
        new_recipe_id=recipe.id,
    )
    db.add(remix)
    
    db.commit()
    db.refresh(recipe)
    return recipe
