"""AI Kitchen service."""

from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.ai.service import get_ai_provider, sanitize_allergens
from app.core.config import settings
from app.models.ai import AIRequest, AIGeneratedRecipe, AIUsageRecord, UserAllergy
from app.schemas.ai import AIRecipeGenerateRequest


def _month_start():
    from datetime import datetime
    now = datetime.utcnow()
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


async def generate_recipe_service(db: Session, user_id, payload: AIRecipeGenerateRequest):
    provider = get_ai_provider()
    try:
        result = await provider.generate_recipe(payload.model_dump())
    except NotImplementedError:
        raise HTTPException(status_code=501, detail="Live AI provider not configured")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI provider error: {exc}")

    # Allergen sanitization - use payload allergies for unauthenticated users, user allergies for authenticated
    if user_id is not None:
        from app.models.ai import UserAllergy
        allergies = [a.allergen for a in db.query(UserAllergy).filter(UserAllergy.user_id == user_id).all()]
    else:
        allergies = payload.allergies or []
    
    if allergies:
        result = sanitize_allergens(result, allergies)

    # Quota check and persistence (skip for unauthenticated users)
    if user_id is not None:
        from app.models.ai import AIUsageRecord
        from sqlalchemy import func
        month = _month_start()
        usage = db.query(AIUsageRecord).filter(
            AIUsageRecord.user_id == user_id, AIUsageRecord.date >= month
        ).first()
        if not usage:
            usage = AIUsageRecord(user_id=user_id, date=month)
            db.add(usage)
            db.flush()
        usage.request_count += 1
        db.commit()

        # Persist request + generated recipe
        req = AIRequest(
            user_id=user_id,
            provider=settings.ai_provider,
            model=settings.ai_default_model,
            input_data=payload.model_dump_json(),
            output_data=str(result),
            status="completed",
        )
        db.add(req)
        db.flush()
        gen = AIGeneratedRecipe(
            request_id=req.id,
            user_id=user_id,
            title=result["title"],
            description=result.get("description"),
            ingredients=str(result.get("ingredients")),
            instructions="\n".join(result.get("instructions", [])),
            prep_time_mins=result.get("preparation_time_mins", 0),
            cook_time_mins=result.get("cooking_time_mins", 0),
            servings=result.get("servings", 1),
            equipment=result.get("equipment"),
            substitutions=result.get("substitutions"),
            nutrition_estimate=result.get("nutrition_estimates"),
            allergen_warnings=", ".join(result.get("allergen_warnings", [])),
            difficulty=result.get("difficulty"),
        )
        db.add(gen)
        db.commit()
        db.refresh(gen)

        return {
            "is_ai_generated": True,
            "title": result["title"],
            "description": result.get("description"),
            "ingredients": result.get("ingredients"),
            "instructions": result.get("instructions"),
            "preparation_time_mins": result.get("preparation_time_mins"),
            "cooking_time_mins": result.get("cooking_time_mins"),
            "servings": result.get("servings"),
            "equipment": result.get("equipment"),
            "substitutions": result.get("substitutions"),
            "nutrition_estimates": result.get("nutrition_estimates"),
            "allergen_warnings": result.get("allergen_warnings"),
            "difficulty": result.get("difficulty"),
            "request_id": str(req.id),
        }
    else:
        # For unauthenticated users, just return the result without persisting
        return {
            "is_ai_generated": True,
            "title": result["title"],
            "description": result.get("description"),
            "ingredients": result.get("ingredients"),
            "instructions": result.get("instructions"),
            "preparation_time_mins": result.get("preparation_time_mins"),
            "cooking_time_mins": result.get("cooking_time_mins"),
            "servings": result.get("servings"),
            "equipment": result.get("equipment"),
            "substitutions": result.get("substitutions"),
            "nutrition_estimates": result.get("nutrition_estimates"),
            "allergen_warnings": result.get("allergen_warnings"),
            "difficulty": result.get("difficulty"),
        }


async def translate_recipe_service(db: Session, user_id, target_language: str, recipe: dict):
    provider = get_ai_provider()
    try:
        result = await provider.translate(recipe, target_language)
    except NotImplementedError:
        raise HTTPException(status_code=501, detail="Live AI provider not configured")
    return result


def list_history(db: Session, user_id, skip: int = 0, limit: int = 20):
    q = db.query(AIGeneratedRecipe).filter(AIGeneratedRecipe.user_id == user_id).order_by(AIGeneratedRecipe.created_at.desc())
    return q.offset(skip).limit(limit).all()


def get_quota(db: Session, user_id):
    from app.models.ai import AIUsageRecord
    from sqlalchemy import func
    month = _month_start()
    usage = db.query(AIUsageRecord).filter(
        AIUsageRecord.user_id == user_id, AIUsageRecord.date >= month
    ).first()
    used = usage.request_count if usage else 0
    limit = 50 if settings.ai_provider == "mock" else 1000
    return {
        "provider": settings.ai_provider,
        "monthly_limit": limit,
        "used_this_month": used,
        "remaining": max(0, limit - used),
    }
