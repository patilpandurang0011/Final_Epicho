"""Authentication service."""

from datetime import datetime, timedelta, timezone
from typing import Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.user import User, Session as UserSession, EmailVerificationToken, user_roles
from app.models.user import Role
from app.schemas.user import Token, UserOut


def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
    user = db.query(User).filter(User.email == email, User.is_deleted == False).first()  # noqa: E712
    if not user:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def create_user_tokens(db: Session, user: User) -> Token:
    access_token = create_access_token({"sub": str(user.id)})
    refresh_token = create_refresh_token({"sub": str(user.id)})
    session = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_token(refresh_token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add(session)
    db.commit()
    return Token(access_token=access_token, refresh_token=refresh_token)


def register_user(db: Session, email: str, password: str, full_name: str, username: Optional[str] = None,
                  diet_preference: Optional[str] = None, city: Optional[str] = None) -> User:
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    if username and db.query(User).filter(User.username == username).first():
        raise HTTPException(status_code=400, detail="Username already taken")
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        username=username,
        account_type="community",
        account_tier="community_free",
        dietary_preference=diet_preference,
        city=city,
    )
    db.add(user)
    db.flush()
    # assign default community role
    role = db.query(Role).filter(Role.name == "community_user").first()
    if role:
        db.execute(user_roles.insert().values(user_id=user.id, role_id=role.id))
    db.commit()
    db.refresh(user)
    return user


def refresh_access_token(db: Session, refresh_token: str) -> Token:
    payload = decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    user_id = payload.get("sub")
    session = (
        db.query(UserSession)
        .filter(UserSession.user_id == user_id, UserSession.is_revoked == False)  # noqa: E712
        .first()
    )
    if not session:
        raise HTTPException(status_code=401, detail="Session not found")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    new_access = create_access_token({"sub": str(user.id)})
    new_refresh = create_refresh_token({"sub": str(user.id)})
    session.refresh_token_hash = hash_password(new_refresh)
    session.expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    db.commit()
    return Token(access_token=new_access, refresh_token=new_refresh)


def logout_user(db: Session, refresh_token: str) -> None:
    payload = decode_token(refresh_token)
    if payload:
        user_id = payload.get("sub")
        db.query(UserSession).filter(UserSession.user_id == user_id).update(
            {UserSession.is_revoked: True}
        )
        db.commit()


def get_user_out(db: Session, user: User) -> UserOut:
    roles = [r.name for r in user.roles]
    return UserOut(
        user_id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        username=user.username,
        account_tier=user.account_tier,
        account_type=user.account_type,
        is_verified=user.is_verified,
        is_active=user.is_active,
        avatar_url=user.avatar_url,
        profile=user.profile,
    )
