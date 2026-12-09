"""Authentication endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token, get_current_user, verify_password
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse, UserPublic

router = APIRouter(prefix="/v1/auth", tags=["Authentication"])


@router.post("/token", response_model=TokenResponse)
def issue_access_token(
    credentials: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate a user and issue a short-lived bearer token."""
    username = credentials.username.strip().lower()
    user = db.execute(
        select(User).where(User.username == username)
    ).scalar_one_or_none()

    if (
        user is None
        or not user.is_active
        or not verify_password(credentials.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenResponse(
        access_token=create_access_token(user.id),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.get("/me", response_model=UserPublic)
def get_my_account(
    current_user: User = Depends(get_current_user),
) -> UserPublic:
    """Return the authenticated user's public account details."""
    return UserPublic.model_validate(current_user)
