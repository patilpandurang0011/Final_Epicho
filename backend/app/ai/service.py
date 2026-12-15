"""Provider-independent AI Kitchen service layer."""

import hashlib
import json
import os
import random
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from app.core.config import settings


class AIProvider(ABC):
    @abstractmethod
    async def generate_recipe(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        ...

    @abstractmethod
    async def translate(self, recipe: Dict[str, Any], target_language: str) -> Dict[str, Any]:
        ...


class MockAIProvider(AIProvider):
    """Offline mock provider for local development without API credits."""

    CUISINE_TEMPLATES = {
        "Indian": {
            "base": "{dish} with aromatic spices",
            "instructions": [
                "Heat oil in a pan over medium heat.",
                "Add chopped onions and sauté until golden.",
                "Add ginger-garlic paste and cook for 1 minute.",
                "Add tomatoes and cook until soft.",
                "Add the main ingredients and spice powders.",
                "Simmer until cooked through.",
                "Garnish with fresh coriander and serve hot.",
            ],
        },
        "Italian": {
            "base": "Classic {dish} Italian-style",
            "instructions": [
                "Heat olive oil in a large pan.",
                "Sauté garlic until fragrant.",
                "Add the main ingredients and cook.",
                "Season with salt, pepper, and herbs.",
                "Finish with fresh basil and grated cheese.",
            ],
        },
    }

    def _dish_name(self, ingredients: List[str], cuisine: str) -> str:
        main = ingredients[0] if ingredients else "vegetables"
        return f"{main.title()} {cuisine or 'Style'} Delight"

    async def generate_recipe(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        ingredients = payload.get("ingredients") or []
        cuisine = payload.get("cuisine_preference") or "Indian"
        diet = payload.get("diet_preference") or "vegetarian"
        taste = payload.get("taste_preference") or "mild"
        servings = int(payload.get("servings") or 2)
        prep = int(payload.get("preparation_time_mins") or 20)
        cook = int(payload.get("cooking_time_mins") or 25)
        equipment = payload.get("cooking_equipment") or []
        allergies = [a.lower() for a in (payload.get("allergies") or [])]
        excluded = [e.lower() for e in (payload.get("excluded_ingredients") or [])]

        dish = self._dish_name(ingredients, cuisine)
        # Filter out ingredients that match any declared allergy (substring match)
        filtered_ings = [
            i for i in ingredients 
            if not any(a in i.lower() or i.lower() in a for a in allergies) 
            and not any(e in i.lower() or i.lower() in e for e in excluded)
        ]
        ing_out = [
            {"name": i, "quantity": round(random.uniform(0.5, 2.0), 1), "unit": "cup"}
            for i in filtered_ings
        ]

        instructions = list(self.CUISINE_TEMPLATES.get(cuisine, self.CUISINE_TEMPLATES["Indian"])["instructions"])

        allergen_warnings: List[str] = []
        if any(a in ("peanut", "peanuts") for a in allergies):
            allergen_warnings.append("This recipe is prepared without peanuts per your allergy declaration.")
        if not allergen_warnings:
            allergen_warnings.append("Contains no declared allergens based on your inputs.")

        return {
            "is_ai_generated": True,
            "title": dish,
            "description": f"A {diet} {taste} {cuisine.lower()} dish made with {', '.join(filtered_ings) or 'pantry ingredients'}.",
            "ingredients": ing_out,
            "instructions": instructions,
            "preparation_time_mins": prep,
            "cooking_time_mins": cook,
            "servings": servings,
            "equipment": ", ".join(equipment) if equipment else "Pan, Knife",
            "substitutions": "Substitute any ingredient with a similar pantry staple.",
            "nutrition_estimates": "Estimated nutrition values. Consult a dietitian for medical advice.",
            "allergen_warnings": allergen_warnings,
            "difficulty": payload.get("difficulty_level") or "medium",
        }

    async def translate(self, recipe: Dict[str, Any], target_language: str) -> Dict[str, Any]:
        title = recipe.get("title", "Recipe")
        suffix = {
            "Hindi": "[हिन्दी अनुवाद]",
            "हिन्दी": "[हिन्दी अनुवाद]",
        }.get(target_language, f"[{target_language}]")
        return {
            "title": f"{title} {suffix}",
            "description": recipe.get("description", ""),
            "language": target_language,
        }


class GeminiAIProvider(AIProvider):
    """Placeholder live provider. Only used when AI_API_KEY is configured."""

    def __init__(self) -> None:
        self.api_key = settings.ai_api_key

    async def generate_recipe(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY not configured")
        # Live implementation would call the provider API here.
        raise NotImplementedError("Live Gemini provider not wired in this build.")

    async def translate(self, recipe: Dict[str, Any], target_language: str) -> Dict[str, Any]:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY not configured")
        raise NotImplementedError("Live Gemini provider not wired in this build.")


def get_ai_provider() -> AIProvider:
    if settings.ai_provider == "mock" or not settings.ai_api_key:
        return MockAIProvider()
    return GeminiAIProvider()


def sanitize_allergens(recipe: Dict[str, Any], allergies: List[str]) -> Dict[str, Any]:
    """Ensure declared allergens are never present in generated ingredients."""
    allergies_l = [a.lower() for a in allergies]
    ingredients = recipe.get("ingredients") or []
    safe = [i for i in ingredients if not any(a in str(i).lower() for a in allergies_l)]
    recipe["ingredients"] = safe
    recipe.setdefault("allergen_warnings", [])
    recipe["allergen_warnings"].append("Declared allergens were filtered out.")
    return recipe


def recipe_hash(payload: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
