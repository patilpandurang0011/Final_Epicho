"""Subscription and payment service."""

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.subscription import (
    Invoice,
    Payment,
    PaymentWebhook,
    Subscription,
    SubscriptionEntitlement,
    SubscriptionPlan,
)
from app.models.user import User
from app.schemas.subscription import SubscriptionCheckoutRequest


def list_plans(db: Session):
    return (
        db.query(SubscriptionPlan)
        .filter(SubscriptionPlan.is_deleted == False, SubscriptionPlan.is_active == True)  # noqa: E712
        .all()
    )


def get_plan(db: Session, plan_id: UUID) -> Optional[SubscriptionPlan]:
    return db.query(SubscriptionPlan).filter(SubscriptionPlan.id == plan_id).first()


def _upsert_entitlements(db: Session, user_id: UUID, plan: SubscriptionPlan, enabled: bool = True) -> None:
    entitlements = {
        "ai_quota_monthly": str(plan.ai_quota_monthly if enabled else 0),
        "ad_free": "true" if (enabled and plan.tier in ("premium", "business_pro")) else "false",
        "advanced_meal_planning": "true" if (enabled and plan.tier in ("premium", "business_pro")) else "false",
    }
    for feature, value in entitlements.items():
        existing = (
            db.query(SubscriptionEntitlement)
            .filter(
                SubscriptionEntitlement.user_id == user_id,
                SubscriptionEntitlement.feature == feature,
            )
            .first()
        )
        if existing:
            existing.enabled = enabled
            existing.value = value
        else:
            db.add(
                SubscriptionEntitlement(
                    user_id=user_id,
                    feature=feature,
                    enabled=enabled,
                    value=value,
                )
            )


def checkout(db: Session, user: User, data: SubscriptionCheckoutRequest):
    plan = get_plan(db, data.plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    amount = plan.price_yearly if data.interval == "yearly" else plan.price_monthly
    if not amount:
        raise HTTPException(status_code=400, detail="Plan not available for this interval")

    provider = (settings.payment_provider or "mock").lower()
    is_mock = provider == "mock" and getattr(settings, "environment", "development") != "production"

    now = datetime.now(timezone.utc)
    end = now + timedelta(days=365 if data.interval == "yearly" else 30)
    ref_prefix = "mock" if is_mock else provider
    external_ref = f"{ref_prefix}_{user.id}_{plan.id}_{int(now.timestamp())}"

    payment = Payment(
        user_id=user.id,
        amount=float(amount),
        currency=plan.currency,
        status="completed" if is_mock else "pending",
        provider=provider,
        external_reference=external_ref,
        paid_at=now if is_mock else None,
    )
    db.add(payment)
    db.flush()

    sub = Subscription(
        user_id=user.id,
        plan_id=plan.id,
        status="active" if is_mock else "pending",
        current_period_start=now,
        current_period_end=end,
        payment_provider=provider,
        external_reference=external_ref,
    )
    db.add(sub)
    db.flush()
    payment.subscription_id = sub.id

    if is_mock:
        invoice = Invoice(
            payment_id=payment.id,
            invoice_number=f"INV-{payment.id}",
            amount=float(amount),
            currency=plan.currency,
        )
        db.add(invoice)
        _upsert_entitlements(db, user.id, plan, enabled=True)

    db.commit()
    return {
        "checkout_url": f"/mock-payment/success?session={payment.external_reference}"
        if is_mock
        else f"/subscriptions/checkout/{payment.external_reference}",
        "session_id": payment.external_reference,
        "subscription_id": str(sub.id),
    }


def verify_webhook_signature(raw_body: bytes, signature: Optional[str], secret: Optional[str]) -> bool:
    if not secret:
        return False
    if not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    provided = signature.strip()
    if provided.startswith("sha256="):
        provided = provided.split("=", 1)[1].strip()
    return hmac.compare_digest(expected, provided)


def handle_payment_webhook(db: Session, raw_body: bytes, signature: Optional[str]) -> dict:
    secret = getattr(settings, "payment_webhook_secret", None)
    if not verify_webhook_signature(raw_body, signature, secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing webhook signature",
        )

    try:
        payload_data = json.loads(raw_body.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON webhook payload") from exc

    event_type = str(payload_data.get("event") or payload_data.get("event_type") or "unknown")
    provider = str(payload_data.get("provider") or settings.payment_provider or "razorpay")

    webhook_record = PaymentWebhook(
        provider=provider,
        event_type=event_type,
        payload=raw_body.decode("utf-8"),
        processed=False,
    )
    db.add(webhook_record)
    db.flush()

    payment_entity = (
        payload_data.get("payload", {}).get("payment", {}).get("entity", {})
        if isinstance(payload_data.get("payload"), dict)
        else {}
    )
    external_ref = (
        payment_entity.get("order_id")
        or payment_entity.get("id")
        or payload_data.get("external_reference")
    )

    if external_ref:
        payment = db.query(Payment).filter(Payment.external_reference == external_ref).first()
        if payment:
            sub = (
                db.query(Subscription)
                .filter(Subscription.id == payment.subscription_id)
                .first()
            )
            plan = get_plan(db, sub.plan_id) if sub else None

            if event_type in ("payment.captured", "order.paid", "subscription.charged"):
                now = datetime.now(timezone.utc)
                payment.status = "completed"
                payment.paid_at = payment.paid_at or now
                if not db.query(Invoice).filter(Invoice.payment_id == payment.id).first():
                    db.add(
                        Invoice(
                            payment_id=payment.id,
                            invoice_number=f"INV-{payment.id}",
                            amount=float(payment.amount),
                            currency=payment.currency,
                        )
                    )
                if sub:
                    sub.status = "active"
                if sub and plan:
                    _upsert_entitlements(db, payment.user_id, plan, enabled=True)
            elif event_type in ("payment.failed",):
                payment.status = "failed"
                if sub:
                    sub.status = "past_due"
            elif event_type in ("refund.created", "payment.refunded"):
                payment.status = "refunded"
                if sub:
                    sub.status = "cancelled"
                if plan:
                    _upsert_entitlements(db, payment.user_id, plan, enabled=False)

    webhook_record.processed = True
    db.commit()
    return {"status": "verified", "event": event_type, "webhook_id": str(webhook_record.id)}


def current_subscription(db: Session, user: User) -> Optional[Subscription]:
    return (
        db.query(Subscription)
        .filter(Subscription.user_id == user.id, Subscription.is_deleted == False)  # noqa: E712
        .order_by(Subscription.created_at.desc())
        .first()
    )


def cancel_subscription(db: Session, user: User) -> Subscription:
    sub = current_subscription(db, user)
    if not sub:
        raise HTTPException(status_code=404, detail="No active subscription")
    sub.cancel_at_period_end = True
    db.commit()
    db.refresh(sub)
    return sub


def check_entitlement(db: Session, user: User, feature: str) -> bool:
    ent = (
        db.query(SubscriptionEntitlement)
        .filter(SubscriptionEntitlement.user_id == user.id, SubscriptionEntitlement.feature == feature)
        .first()
    )
    return bool(ent and ent.enabled)
