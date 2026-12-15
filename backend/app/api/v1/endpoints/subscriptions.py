"""Subscription and payment endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, get_optional_user
from app.models.user import User
from app.schemas.subscription import (
    EntitlementCheck,
    SubscriptionCheckoutRequest,
    SubscriptionCheckoutResponse,
    SubscriptionOut,
    SubscriptionPlanOut,
)
from app.services.subscription_service import (
    cancel_subscription,
    check_entitlement,
    checkout,
    current_subscription,
    handle_payment_webhook,
    list_plans,
)

router = APIRouter()


@router.get("/plans", response_model=List[SubscriptionPlanOut])
def list_plans_endpoint(
    db: Session = Depends(get_db),
    _: Optional[User] = Depends(get_optional_user),
):
    return list_plans(db)


@router.get("/current", response_model=Optional[SubscriptionOut])
def current_subscription_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sub = current_subscription(db, current_user)
    if not sub:
        return None
    return SubscriptionOut(
        id=str(sub.id),
        user_id=str(sub.user_id),
        plan_id=str(sub.plan_id),
        status=sub.status,
        current_period_start=sub.current_period_start.isoformat(),
        current_period_end=sub.current_period_end.isoformat(),
        cancel_at_period_end=sub.cancel_at_period_end,
        payment_provider=sub.payment_provider,
    )


@router.post("/checkout", response_model=SubscriptionCheckoutResponse)
def checkout_endpoint(
    data: SubscriptionCheckoutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return checkout(db, current_user, data)


@router.post("/cancel")
def cancel_subscription_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sub = cancel_subscription(db, current_user)
    return {"message": "Subscription will cancel at period end", "subscription_id": str(sub.id)}


@router.get("/entitlements/{feature}", response_model=EntitlementCheck)
def entitlement_endpoint(
    feature: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    enabled = check_entitlement(db, current_user, feature)
    return EntitlementCheck(feature=feature, enabled=enabled)


@router.post("/payments/webhook")
async def payment_webhook(
    request: Request,
    db: Session = Depends(get_db),
    x_razorpay_signature: Optional[str] = Header(default=None, alias="X-Razorpay-Signature"),
    x_webhook_signature: Optional[str] = Header(default=None, alias="X-Webhook-Signature"),
):
    raw_body = await request.body()
    signature = x_razorpay_signature or x_webhook_signature
    return handle_payment_webhook(db, raw_body, signature)
