"""AI Kitchen endpoints."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.dependencies import get_current_user, get_optional_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.ai import (
    AIHistoryItem,
    AIQuotaOut,
    AIRecipeGenerateRequest,
    AIRecipeGenerateResponse,
    AIRecipeCustomizeRequest,
    AITranslateRequest,
)
from app.services.ai_service import get_quota, generate_recipe_service, list_history, translate_recipe_service
from sqlalchemy.orm import Session

router = APIRouter()


@router.post("/generate", response_model=AIRecipeGenerateResponse)
async def generate_recipe_alias(
    payload: AIRecipeGenerateRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    # Create a temporary user ID for unauthenticated requests
    user_id = current_user.id if current_user else None
    return await generate_recipe_service(db, user_id, payload)


@router.post("/recipes/generate", response_model=AIRecipeGenerateResponse)
async def generate_recipe(
    payload: AIRecipeGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await generate_recipe_service(db, current_user.id, payload)


@router.post("/recipes/customize")
def customize_recipe(
    payload: AIRecipeCustomizeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return {"message": "Customization preview (mock)", "recipe_id": str(payload.recipe_id), "adjustments": payload.adjustments}


@router.post("/translate")
async def translate(
    payload: AITranslateRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    user_id = current_user.id if current_user else None
    return await translate_recipe_service(db, user_id, payload.target_language, payload.recipe)


@router.get("/history", response_model=List[AIHistoryItem])
def history(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = list_history(db, current_user.id, skip=skip, limit=limit)
    return [
        AIHistoryItem(
            id=str(i.id),
            title=i.title,
            description=i.description,
            is_saved=i.is_saved,
            created_at=i.created_at.isoformat(),
        )
        for i in items
    ]


@router.get("/usage", response_model=AIQuotaOut)
def usage(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_quota(db, current_user.id)


@router.get("/quota", response_model=AIQuotaOut)
def quota(
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    if not current_user:
        return AIQuotaOut(provider="mock", monthly_limit=50, used_this_month=0, remaining=50)
    return get_quota(db, current_user.id)
