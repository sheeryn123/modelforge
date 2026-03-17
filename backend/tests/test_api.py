"""Integration tests for API endpoints."""
import pytest


class TestRootEndpoints:
    @pytest.mark.asyncio
    async def test_root(self, client):
        response = await client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "ModelForge"

    @pytest.mark.asyncio
    async def test_health(self, client):
        response = await client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_openapi_schema(self, client):
        response = await client.get("/openapi.json")
        assert response.status_code == 200
        schema = response.json()
        assert schema["info"]["title"] == "ModelForge"


class TestAuthEndpoints:
    @pytest.mark.asyncio
    async def test_register(self, client, sample_user_data):
        response = await client.post("/api/v1/auth/register", json=sample_user_data)
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == sample_user_data["email"]
        assert data["username"] == sample_user_data["username"]

    @pytest.mark.asyncio
    async def test_register_duplicate(self, client, sample_user_data):
        await client.post("/api/v1/auth/register", json=sample_user_data)
        response = await client.post("/api/v1/auth/register", json=sample_user_data)
        assert response.status_code in (409, 422, 500)

    @pytest.mark.asyncio
    async def test_unauthenticated_access(self, client):
        response = await client.get("/api/v1/models")
        assert response.status_code == 401
