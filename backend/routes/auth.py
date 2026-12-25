"""
backend/routes/auth.py
Staff authentication & RBAC management endpoints (Phase 12):
  POST /auth/login           -> returns JWT access token (rate limited)
  GET  /auth/me              -> authenticated user profile
  POST /auth/change-password -> change own password (bcrypt verified)
  POST /auth/register        -> ADMIN-only staff account creation
  GET  /auth/users           -> ADMIN/MANAGER list users
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import User
from backend.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    TokenResponse,
    UserCreateRequest,
    UserOut,
)
from backend.security import (
    check_login_rate_limit,
    clear_login_rate_limit,
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
    write_audit_log,
)

router = APIRouter(prefix="/auth", tags=["Authentication & Staff"])


@router.post("/login", response_model=TokenResponse, summary="Authenticate staff and receive JWT")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:{payload.username.strip().lower()}"
    check_login_rate_limit(rate_key)

    user = db.query(User).filter(User.username == payload.username.strip()).first()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        write_audit_log(db, None, "LOGIN_FAILED", "user", payload.username.strip(), f"ip={client_ip}")
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password.")

    clear_login_rate_limit(rate_key)
    token = create_access_token(user)
    write_audit_log(db, user, "LOGIN_SUCCESS", "user", str(user.id), f"role={user.role}")
    db.commit()

    return TokenResponse(
        access_token=token,
        role=user.role,
        username=user.username,
        full_name=user.full_name,
    )


@router.get("/me", response_model=UserOut, summary="Get authenticated staff profile")
def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/change-password", summary="Change authenticated user's password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if payload.new_password == payload.current_password:
        raise HTTPException(status_code=400, detail="New password must be different from current password.")

    current_user.password_hash = hash_password(payload.new_password)
    write_audit_log(db, current_user, "PASSWORD_CHANGED", "user", str(current_user.id), "self-service")
    db.commit()
    return {"status": "ok", "message": "Password updated successfully."}


@router.post("/register", response_model=UserOut, status_code=201, summary="Create staff account (ADMIN only)")
def register_user(
    payload: UserCreateRequest,
    admin_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    username = payload.username.strip()
    if db.query(User).filter(User.username == username).first():
        raise HTTPException(status_code=409, detail="Username already exists.")

    user = User(
        username=username,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.flush()
    write_audit_log(db, admin_user, "USER_CREATED", "user", str(user.id), f"username={username}, role={payload.role}")
    db.commit()
    db.refresh(user)
    return user


@router.get("/users", response_model=list[UserOut], summary="List staff users (ADMIN/MANAGER)")
def list_users(
    _user: User = Depends(require_roles("ADMIN", "MANAGER")),
    db: Session = Depends(get_db),
):
    return db.query(User).order_by(User.id).all()
