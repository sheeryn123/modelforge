"""Authentication service: registration, login, token management."""
from datetime import timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
    verify_token_type,
)
from app.models.user import User
from app.schemas.user import TokenResponse, UserCreate


class AuthService:
    """Handles user authentication flows."""

    async def register(self, db: AsyncSession, data: UserCreate) -> User:
        """Register a new user account.

        Raises:
            ConflictError: If email or username already exists.
        """
        # Check email uniqueness
        result = await db.execute(select(User).where(User.email == data.email))
        if result.scalar_one_or_none():
            raise ConflictError("Email already registered")

        # Check username uniqueness
        result = await db.execute(select(User).where(User.username == data.username))
        if result.scalar_one_or_none():
            raise ConflictError("Username already taken")

        user = User(
            email=data.email,
            username=data.username,
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
        )
        db.add(user)
        await db.flush()
        await db.refresh(user)
        return user

    async def authenticate(
        self, db: AsyncSession, username: str, password: str
    ) -> User:
        """Authenticate a user by username/email and password.

        Raises:
            ValidationError: If credentials are invalid.
        """
        # Try username first, then email
        result = await db.execute(
            select(User).where(
                (User.username == username) | (User.email == username)
            )
        )
        user = result.scalar_one_or_none()

        if user is None or not verify_password(password, user.hashed_password):
            raise ValidationError("Invalid username or password")

        if not user.is_active:
            raise ValidationError("Account is deactivated")

        return user

    def create_tokens(self, user: User) -> TokenResponse:
        """Generate access and refresh tokens for a user."""
        access_token = create_access_token(
            subject=user.id,
            extra_claims={"username": user.username, "is_superuser": user.is_superuser},
        )
        refresh_token = create_refresh_token(subject=user.id)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    async def refresh_tokens(
        self, db: AsyncSession, refresh_token: str
    ) -> TokenResponse:
        """Exchange a refresh token for new access/refresh tokens.

        Raises:
            ValidationError: If the refresh token is invalid.
        """
        try:
            payload = verify_token_type(refresh_token, "refresh")
        except Exception:
            raise ValidationError("Invalid refresh token")

        user_id = int(payload["sub"])
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        if user is None or not user.is_active:
            raise ValidationError("User not found or inactive")

        return self.create_tokens(user)

    async def update_password(
        self,
        db: AsyncSession,
        user: User,
        current_password: str,
        new_password: str,
    ) -> None:
        """Update a user's password.

        Raises:
            ValidationError: If the current password is wrong.
        """
        if not verify_password(current_password, user.hashed_password):
            raise ValidationError("Current password is incorrect")

        user.hashed_password = hash_password(new_password)
        await db.flush()
