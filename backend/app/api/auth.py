from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import (
    create_access_token,
    get_current_user,
    get_db,
    hash_password,
    require_roles,
    verify_password,
)
from ..models import User
from ..schemas import LoginRequest, RegisterRequest, StaffCreateRequest, TokenResponse, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.execute(select(User).where(User.university_email == body.email.lower())).scalars().first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is disabled")
    return TokenResponse(access_token=create_access_token(user), user=UserOut.model_validate(user))


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    """Public registration. Always creates a student - roles are never trusted
    from an unauthenticated caller (prevents privilege escalation)."""
    email = body.email.lower()
    if db.execute(select(User).where(User.university_email == email)).scalars().first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        full_name=body.full_name,
        university_email=email,
        password_hash=hash_password(body.password),
        role="student",
        home_campus_id=body.home_campus_id,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return TokenResponse(access_token=create_access_token(user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)


@router.post("/staff", response_model=UserOut, status_code=201)
def create_staff(body: StaffCreateRequest, admin=Depends(require_roles("admin")), db: Session = Depends(get_db)):
    """Admin-only: grant a privileged role (lecturer, scheduler).

    A campus admin is scoped to their own campus and can never mint another
    admin: provisioning of admins is a platform-operator action, not a
    self-service one.
    """
    if admin.home_campus_id != body.home_campus_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You may only create staff on your home campus")
    if body.role == "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admins cannot create other admins")
    email = body.email.lower()
    if db.execute(select(User).where(User.university_email == email)).scalars().first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        full_name=body.full_name,
        university_email=email,
        password_hash=hash_password(body.password),
        role=body.role,
        home_campus_id=body.home_campus_id,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return UserOut.model_validate(user)
