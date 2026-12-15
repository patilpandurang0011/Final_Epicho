"""Recipe endpoints."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.dependencies import get_current_user, get_optional_user
from app.core.database import get_db
from app.models.recipe import Recipe
from app.models.user import User
from app.schemas.recipe import (
    RecipeCollectionCreate,
    RecipeCollectionOut,
    RecipeCreate,
    RecipeOut,
    RecipeReviewCreate,
    RecipeReviewOut,
    RecipeUpdate,
)
from app.services.recipe_service import (
    create_collection,
    create_recipe,
    create_review,
    delete_recipe,
    get_recipe,
    list_recipes,
    remix_recipe,
    toggle_recipe_like,
    update_recipe,
)
from sqlalchemy.orm import Session

router = APIRouter()


@router.get("/", response_model=List[RecipeOut])
def list_recipes_endpoint(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    recipes = list_recipes(db, skip=skip, limit=limit)
    return _to_out(db, recipes, current_user)


@router.post("/", response_model=RecipeOut, status_code=status.HTTP_200_OK)
def create_recipe_endpoint(
    data: RecipeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    recipe = create_recipe(db, current_user, data)
    return _to_out(db, [recipe], current_user)[0]


@router.get("/{recipe_id}", response_model=RecipeOut)
def get_recipe_endpoint(
    recipe_id: UUID,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    recipe = get_recipe(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
    return _to_out(db, [recipe], current_user)[0]


@router.patch("/{recipe_id}", response_model=RecipeOut)
def update_recipe_endpoint(
    recipe_id: UUID,
    data: RecipeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    recipe = get_recipe(db, recipe_id)
    if not recipe or recipe.author_id != current_user.id:
        raise HTTPException(status_code=404, detail="Recipe not found")
    recipe = update_recipe(db, recipe, data)
    return _to_out(db, [recipe], current_user)[0]


@router.delete("/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recipe_endpoint(
    recipe_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    recipe = get_recipe(db, recipe_id)
    if not recipe or recipe.author_id != current_user.id:
        raise HTTPException(status_code=404, detail="Recipe not found")
    delete_recipe(db, recipe)
    return None


@router.post("/{recipe_id}/like", response_model=dict)
def like_recipe(
    recipe_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    liked = toggle_recipe_like(db, current_user, recipe_id)
    return {"liked": liked}


@router.post("/{recipe_id}/reviews", response_model=RecipeReviewOut, status_code=status.HTTP_201_CREATED)
def add_review(
    recipe_id: UUID,
    data: RecipeReviewCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    review = create_review(db, current_user, recipe_id, data.rating, data.comment)
    return review


@router.post("/{recipe_id}/remix", response_model=RecipeOut, status_code=status.HTTP_200_OK)
def remix_recipe_endpoint(
    recipe_id: UUID,
    data: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    twist_notes = data.get("twist_notes", "")
    recipe = remix_recipe(db, current_user, recipe_id, twist_notes)
    return _to_out(db, [recipe], current_user)[0]


@router.post("/collections", response_model=RecipeCollectionOut, status_code=status.HTTP_201_CREATED)
def create_collection_endpoint(
    data: RecipeCollectionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_collection(db, current_user, data)


def _to_out(db, recipes: List[Recipe], current_user: Optional[User]):
    liked_ids = set()
    saved_ids = set()
    if current_user:
        from app.models.social import Like, Save
        liked_ids = {l[0] for l in db.query(Like.recipe_id).filter(Like.user_id == current_user.id).all()}
        saved_ids = {s[0] for s in db.query(Save.recipe_id).filter(Save.user_id == current_user.id).all()}
    out = []
    for r in recipes:
        ingredients = [
            {
                "id": str(i.id),
                "recipe_id": str(i.recipe_id),
                "ingredient_name": i.ingredient_name,
                "quantity": float(i.quantity) if i.quantity else None,
                "unit": i.unit,
                "notes": i.notes,
                "sort_order": i.sort_order,
            }
            for i in r.ingredients
        ]
        steps = [
            {
                "id": str(s.id),
                "recipe_id": str(s.recipe_id),
                "step_number": s.step_number,
                "instruction": s.instruction,
                "duration_mins": s.duration_mins,
            }
            for s in r.steps
        ]
        out.append(RecipeOut(
            id=str(r.id),
            recipe_id=str(r.id),
            author_id=str(r.author_id),
            title=r.title,
            description=r.description,
            cuisine_type=r.cuisine_type,
            diet_type=r.diet_type,
            difficulty=r.difficulty,
            prep_time_mins=r.prep_time_mins,
            cook_time_mins=r.cook_time_mins,
            servings=r.servings,
            equipment=r.equipment,
            is_published=r.is_published,
            is_ai_generated=r.is_ai_generated,
            likes_count=r.likes_count,
            saves_count=r.saves_count,
            views_count=r.views_count,
            average_rating=float(r.average_rating),
            created_at=r.created_at.isoformat(),
            updated_at=r.updated_at.isoformat(),
            ingredients=ingredients,
            steps=steps,
            is_liked=r.id in liked_ids,
            is_saved=r.id in saved_ids,
            is_owner=current_user is not None and r.author_id == current_user.id,
            parent_recipe_id=str(r.parent_recipe_id) if r.parent_recipe_id else None,
        ))
    return out
