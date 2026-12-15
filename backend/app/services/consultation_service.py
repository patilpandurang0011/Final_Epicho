"""Consultation service."""

from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.business import NutritionistProfile
from app.models.consultation import (
    Appointment,
    AvailabilitySlot,
    ConsultationRequest,
    ConsentRecord,
)
from app.models.user import User
from app.schemas.consultation import (
    AppointmentCreate,
    AvailabilitySlotCreate,
    ConsultationRequestCreate,
    ConsentRecordCreate,
)


def list_nutritionists(db: Session, skip: int = 0, limit: int = 20):
    return db.query(NutritionistProfile).join(NutritionistProfile.business).filter(
        NutritionistProfile.business.has(is_verified=True)
    ).offset(skip).limit(limit).all()


def create_slot(db: Session, professional: User, data: AvailabilitySlotCreate) -> AvailabilitySlot:
    slot = AvailabilitySlot(
        professional_id=professional.id,
        starts_at=data.starts_at,
        ends_at=data.ends_at,
        slot_type=data.slot_type,
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


def list_slots(db: Session, professional_id: Optional[UUID] = None):
    q = db.query(AvailabilitySlot).filter(AvailabilitySlot.is_deleted == False)  # noqa: E712
    if professional_id:
        q = q.filter(AvailabilitySlot.professional_id == professional_id)
    return q.order_by(AvailabilitySlot.starts_at).all()


def book_appointment(db: Session, client: User, data: AppointmentCreate) -> Appointment:
    slot = db.query(AvailabilitySlot).filter(AvailabilitySlot.id == data.slot_id).first()
    if not slot or slot.is_booked:
        raise HTTPException(status_code=400, detail="Slot unavailable")
    appointment = Appointment(
        slot_id=data.slot_id,
        professional_id=slot.professional_id,
        client_id=client.id,
        starts_at=slot.starts_at,
        ends_at=slot.ends_at,
        notes=data.notes,
    )
    slot.is_booked = True
    db.add(appointment)
    db.commit()
    db.refresh(appointment)
    return appointment


def request_consultation(db: Session, client: User, data: ConsultationRequestCreate) -> ConsultationRequest:
    req = ConsultationRequest(
        professional_id=data.professional_id,
        client_id=client.id,
        subject=data.subject,
        message=data.message,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


def grant_consent(db: Session, client: User, data: ConsentRecordCreate) -> ConsentRecord:
    consent = ConsentRecord(
        client_id=client.id,
        professional_id=data.professional_id,
        purpose=data.purpose,
        granted=True,
        version="1.0",
    )
    from datetime import datetime, timezone
    consent.granted_at = datetime.now(timezone.utc)
    db.add(consent)
    db.commit()
    db.refresh(consent)
    return consent
