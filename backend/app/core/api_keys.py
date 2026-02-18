"""API key generation and management utilities."""
import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.security import hash_api_key, verify_api_key_hash
from app.models.user import APIKey


def generate_api_key() -> str:
    """Generate a cryptographically secure API key.

    Format: ``mf_<48 random alphanumeric chars>``
    Total length: ~52 characters.

    Returns:
        The raw API key (only shown once to the user).
    """
    alphabet = string.ascii_letters + string.digits
    random_part = "".join(secrets.choice(alphabet) for _ in range(settings.API_KEY_LENGTH))
    return f"{settings.API_KEY_PREFIX}{random_part}"


def extract_prefix(raw_key: str) -> str:
    """Extract the key prefix used for DB lookup (prefix + first 8 chars)."""
    return raw_key[: len(settings.API_KEY_PREFIX) + 8]


async def create_api_key(
    db: AsyncSession,
    user_id: int,
    name: str,
    scopes: Optional[List[str]] = None,
    expires_in_days: Optional[int] = None,
) -> tuple[str, APIKey]:
    """Create a new API key for a user.

    Args:
        db: Database session.
        user_id: Owning user ID.
        name: Human-readable name for the key.
        scopes: Permission scopes (e.g., ``["inference", "registry:read"]``).
        expires_in_days: Optional expiration in days from now.

    Returns:
        Tuple of (raw_key, APIKey record). The raw key is only available at
        creation time and must be shown to the user immediately.
    """
    raw_key = generate_api_key()
    key_hash = hash_api_key(raw_key)
    prefix = extract_prefix(raw_key)

    expires_at = None
    if expires_in_days is not None:
        expires_at = datetime.now(timezone.utc) + timedelta(days=expires_in_days)

    api_key = APIKey(
        key_hash=key_hash,
        key_prefix=prefix,
        name=name,
        user_id=user_id,
        scopes=scopes or [],
        is_active=True,
        expires_at=expires_at,
    )
    db.add(api_key)
    await db.flush()
    await db.refresh(api_key)

    return raw_key, api_key


async def revoke_api_key(
    db: AsyncSession,
    key_id: int,
    user_id: int,
) -> bool:
    """Revoke (deactivate) an API key.

    Returns:
        True if the key was found and revoked, False otherwise.
    """
    result = await db.execute(
        select(APIKey).where(APIKey.id == key_id, APIKey.user_id == user_id)
    )
    key_record = result.scalar_one_or_none()
    if key_record is None:
        return False

    key_record.is_active = False
    await db.flush()
    return True


async def list_api_keys(
    db: AsyncSession,
    user_id: int,
    include_revoked: bool = False,
) -> List[APIKey]:
    """List all API keys for a user.

    Args:
        db: Database session.
        user_id: Owning user ID.
        include_revoked: Whether to include deactivated keys.

    Returns:
        List of APIKey records (never includes the raw key).
    """
    query = select(APIKey).where(APIKey.user_id == user_id)
    if not include_revoked:
        query = query.where(APIKey.is_active == True)  # noqa: E712
    query = query.order_by(APIKey.created_at.desc())

    result = await db.execute(query)
    return list(result.scalars().all())


async def delete_expired_keys(db: AsyncSession) -> int:
    """Purge all expired API keys. Returns count of deleted keys."""
    now = datetime.now(timezone.utc)
    result = await db.execute(
        delete(APIKey).where(
            APIKey.expires_at.isnot(None),
            APIKey.expires_at < now,
        )
    )
    return result.rowcount


def check_scope(key_scopes: List[str], required_scope: str) -> bool:
    """Check if an API key has the required scope.

    Supports wildcard scopes like ``"*"`` (full access) and
    prefix matching like ``"registry:*"`` matching ``"registry:read"``.
    """
    if "*" in key_scopes:
        return True

    for scope in key_scopes:
        if scope == required_scope:
            return True
        # Prefix wildcard: "registry:*" matches "registry:read"
        if scope.endswith(":*"):
            prefix = scope[:-1]  # "registry:"
            if required_scope.startswith(prefix):
                return True

    return False
