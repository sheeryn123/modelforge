"""Tests for authentication: registration, login, token management."""
import pytest
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
    verify_token_type,
)


class TestPasswordHashing:
    def test_hash_and_verify(self):
        password = "securepassword123"
        hashed = hash_password(password)
        assert hashed != password
        assert verify_password(password, hashed)

    def test_wrong_password_fails(self):
        hashed = hash_password("correct")
        assert not verify_password("wrong", hashed)

    def test_different_hashes_for_same_password(self):
        h1 = hash_password("same")
        h2 = hash_password("same")
        assert h1 != h2  # bcrypt salts differ


class TestJWTTokens:
    def test_create_and_decode_access_token(self):
        token = create_access_token(subject=42)
        payload = decode_token(token)
        assert payload["sub"] == "42"
        assert payload["type"] == "access"

    def test_create_refresh_token(self):
        token = create_refresh_token(subject=42)
        payload = decode_token(token)
        assert payload["sub"] == "42"
        assert payload["type"] == "refresh"

    def test_verify_token_type_success(self):
        token = create_access_token(subject=1)
        payload = verify_token_type(token, "access")
        assert payload["sub"] == "1"

    def test_verify_token_type_mismatch(self):
        token = create_access_token(subject=1)
        with pytest.raises(Exception):
            verify_token_type(token, "refresh")

    def test_extra_claims(self):
        token = create_access_token(subject=1, extra_claims={"role": "admin"})
        payload = decode_token(token)
        assert payload["role"] == "admin"


class TestAuthAPI:
    @pytest.mark.asyncio
    async def test_health_check(self, client):
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
