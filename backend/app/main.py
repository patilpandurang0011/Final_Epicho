"""EpiCho FastAPI application."""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.api import api_router
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.models.user import Permission, Role, User, user_roles, role_permissions

# Create all tables (Alembic is the source of truth for migrations; this is a dev fallback)
Base.metadata.create_all(bind=engine)


DEFAULT_ROLES = [
    ("super_admin", "Super Administrator", "Full platform access"),
    ("technical_admin", "Technical Admin", "System and infrastructure"),
    ("content_moderator", "Content Moderator", "Moderate user content"),
    ("verification_admin", "Verification Admin", "Review business verification"),
    ("ranking_admin", "Ranking Admin", "Manage rankings"),
    ("finance_admin", "Finance Admin", "Payments and subscriptions"),
    ("support_admin", "Support Admin", "User support"),
    ("analytics_admin", "Analytics Admin", "Platform analytics"),
    ("community_user", "Community User", "Standard registered user"),
]

DEFAULT_PERMISSIONS = [
    ("users:read", "users", "read", "Read users"),
    ("users:write", "users", "write", "Manage users"),
    ("roles:read", "roles", "read", "Read roles"),
    ("moderation:read", "moderation", "read", "Read moderation reports"),
    ("moderation:write", "moderation", "write", "Moderate content"),
    ("recipes:read", "recipes", "read", "Read recipes"),
    ("recipes:write", "recipes", "write", "Manage recipes"),
    ("ai:generate", "ai", "generate", "Generate AI recipes"),
    ("subscriptions:read", "subscriptions", "read", "Read subscriptions"),
]


def _seed_defaults(db):
    for name, display, desc in DEFAULT_ROLES:
        if not db.query(Role).filter(Role.name == name).first():
            db.add(Role(name=name, display_name=display, description=desc, is_system=True))
    db.flush()
    for name, resource, action, desc in DEFAULT_PERMISSIONS:
        if not db.query(Permission).filter(Permission.name == name).first():
            db.add(Permission(name=name, resource=resource, action=action, description=desc))
    db.flush()
    # Grant all permissions to super_admin
    super_admin = db.query(Role).filter(Role.name == "super_admin").first()
    if super_admin:
        for perm in db.query(Permission).all():
            exists = db.query(role_permissions).filter(
                role_permissions.c.role_id == super_admin.id,
                role_permissions.c.permission_id == perm.id,
            ).first()
            if not exists:
                db.execute(role_permissions.insert().values(role_id=super_admin.id, permission_id=perm.id))
    
    # Create admin user if not exists
    from app.core.security import hash_password
    admin_email = "admin@epicho.com"
    if not db.query(User).filter(User.email == admin_email).first():
        admin_user = User(
            email=admin_email,
            password_hash=hash_password("AdminSecret123!"),
            full_name="EpiCho Admin",
            username="admin",
            account_tier="admin",
            account_type="admin",
            is_active=True,
            is_verified=True,
            is_superuser=True,
        )
        db.add(admin_user)
        db.flush()
        # Assign super_admin role
        if super_admin:
            db.execute(user_roles.insert().values(user_id=admin_user.id, role_id=super_admin.id))
    
    db.commit()


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, version="1.0.0", docs_url="/docs", openapi_url="/api/v1/openapi.json")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_url, "http://localhost:3000", "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.on_event("startup")
    def _startup():
        from sqlalchemy.orm import Session

        db = SessionLocal()
        try:
            _seed_defaults(db)
        finally:
            db.close()

    @app.get("/")
    def root():
        return {"platform": "EpiCho", "status": "ok", "version": "1.0.0"}

    @app.get("/health")
    def health():
        return {"status": "healthy", "database": "connected"}

    @app.exception_handler(SQLAlchemyError)
    async def db_error_handler(request: Request, exc: SQLAlchemyError):
        return JSONResponse(status_code=500, content={"detail": "Database error"})

    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
