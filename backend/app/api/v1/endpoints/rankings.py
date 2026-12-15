"""Rankings and Hidden Gems endpoints."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.dependencies import get_current_user, get_optional_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.ranking import (
    HiddenGemOut,
    RankingCreate,
    RankingEntryOut,
    RankingOut,
    RankingVoteCreate,
)
from app.services.ranking_service import create_ranking, get_ranking, list_hidden_gems, list_rankings, vote_ranking
from sqlalchemy.orm import Session

router = APIRouter()


@router.get("/hidden-gems", response_model=List[HiddenGemOut])
def hidden_gems_endpoint(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: Optional[User] = Depends(get_optional_user),
):
    gems = list_hidden_gems(db, skip=skip, limit=limit)
    return [
        HiddenGemOut(
            id=str(g.id),
            entity_type=g.entity_type,
            entity_id=str(g.entity_id),
            selected_at=g.selected_at.isoformat(),
            reason=g.reason,
            is_active=g.is_active,
        )
        for g in gems
    ]


@router.get("/hidden-gems/archive", response_model=List[HiddenGemOut])
def hidden_gems_archive_endpoint(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: Optional[User] = Depends(get_optional_user),
):
    from app.models.ranking import HiddenGem
    gems = db.query(HiddenGem).filter(HiddenGem.is_active == False).order_by(HiddenGem.selected_at.desc()).offset(skip).limit(limit).all()  # noqa: E712
    return [
        HiddenGemOut(
            id=str(g.id),
            entity_type=g.entity_type,
            entity_id=str(g.entity_id),
            selected_at=g.selected_at.isoformat(),
            reason=g.reason,
            is_active=g.is_active,
        )
        for g in gems
    ]


@router.get("/methodology")
def methodology_endpoint():
    return {
        "methodology": "Bayesian scoring with Wilson confidence intervals. Rankings consider: verified votes, engagement quality, recency, fraud/bot detection via rate limiting and behavioral analysis. Sponsored entries are clearly labelled and never influence organic rankings."
    }


@router.get("/", response_model=List[RankingOut])
def list_rankings_endpoint(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: Optional[User] = Depends(get_optional_user),
):
    return list_rankings(db, skip=skip, limit=limit)


@router.post("/", response_model=RankingOut, status_code=201)
def create_ranking_endpoint(
    data: RankingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_ranking(db, data)


@router.get("/{ranking_id}", response_model=RankingOut)
def get_ranking_endpoint(
    ranking_id: UUID,
    db: Session = Depends(get_db),
    _: Optional[User] = Depends(get_optional_user),
):
    ranking = get_ranking(db, ranking_id)
    if not ranking:
        raise HTTPException(status_code=404, detail="Ranking not found")
    return ranking


@router.get("/{ranking_id}/entries", response_model=List[RankingEntryOut])
def ranking_entries(
    ranking_id: UUID,
    db: Session = Depends(get_db),
):
    from app.models.ranking import RankingEntry
    entries = db.query(RankingEntry).filter(RankingEntry.ranking_id == ranking_id).order_by(RankingEntry.rank_position).all()
    return [
        RankingEntryOut(
            id=str(e.id),
            ranking_id=str(e.ranking_id),
            entity_type=e.entity_type,
            entity_id=str(e.entity_id),
            score=float(e.score),
            rank_position=e.rank_position,
            vote_count=e.vote_count,
        )
        for e in entries
    ]


@router.post("/vote", response_model=dict)
def vote_endpoint(
    data: RankingVoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    voted = vote_ranking(db, current_user, data)
    return {"voted": voted}
