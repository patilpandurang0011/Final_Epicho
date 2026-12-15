"""Consultation endpoints."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.dependencies import get_current_user, get_optional_user
from app.core.database import get_db
from app.models.business import NutritionistProfile
from app.models.user import User
from app.schemas.consultation import (
    AppointmentCreate,
    AppointmentOut,
    AvailabilitySlotCreate,
    AvailabilitySlotOut,
    ConsultationRequestCreate,
    ConsultationRequestOut,
    ConsentRecordCreate,
    ConsentRecordOut,
    NutritionistOut,
)
from app.services.consultation_service import (
    book_appointment,
    create_slot,
    grant_consent,
    list_nutritionists,
    list_slots,
    request_consultation,
)
from sqlalchemy.orm import Session

router = APIRouter()


@router.get("/nutritionists", response_model=List[NutritionistOut])
def list_nutritionists_endpoint(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: Optional[User] = Depends(get_optional_user),
):
    return list_nutritionists(db, skip=skip, limit=limit)


@router.post("/slots", response_model=AvailabilitySlotOut, status_code=201)
def create_slot_endpoint(
    data: AvailabilitySlotCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_slot(db, current_user, data)


@router.get("/slots", response_model=List[AvailabilitySlotOut])
def list_slots_endpoint(
    professional_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: Optional[User] = Depends(get_optional_user),
):
    return [
        AvailabilitySlotOut(
            id=str(s.id),
            professional_id=str(s.professional_id),
            starts_at=s.starts_at.isoformat(),
            ends_at=s.ends_at.isoformat(),
            is_booked=s.is_booked,
        )
        for s in list_slots(db, professional_id=professional_id)
    ]


@router.post("/appointments", response_model=AppointmentOut, status_code=201)
def book_appointment_endpoint(
    data: AppointmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    appt = book_appointment(db, current_user, data)
    return AppointmentOut(
        id=str(appt.id),
        professional_id=str(appt.professional_id),
        client_id=str(appt.client_id),
        starts_at=appt.starts_at.isoformat(),
        ends_at=appt.ends_at.isoformat(),
        status=appt.status,
        fee=float(appt.fee) if appt.fee else None,
        notes=appt.notes,
    )


@router.post("/requests", response_model=ConsultationRequestOut, status_code=201)
def request_consultation_endpoint(
    data: ConsultationRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    req = request_consultation(db, current_user, data)
    return ConsultationRequestOut(
        id=str(req.id),
        professional_id=str(req.professional_id),
        client_id=str(req.client_id),
        subject=req.subject,
        message=req.message,
        status=req.status,
        created_at=req.created_at.isoformat(),
    )


@router.post("/consent", response_model=ConsentRecordOut, status_code=201)
def grant_consent_endpoint(
    data: ConsentRecordCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    consent = grant_consent(db, current_user, data)
    return ConsentRecordOut(
        id=str(consent.id),
        client_id=str(consent.client_id),
        professional_id=str(consent.professional_id),
        purpose=consent.purpose,
        granted=consent.granted,
        version=consent.version,
    )
