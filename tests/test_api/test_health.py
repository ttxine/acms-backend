"""API smoke tests for FastAPI application entry point and health endpoint."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

pytestmark = pytest.mark.asyncio


async def test_health_endpoint_returns_ok() -> None:
    """Test GET /health returns 200 and service status payload."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert "project" in payload
    assert "environment" in payload


async def test_cors_headers_present_for_cross_origin_request() -> None:
    """Test CORS middleware allows cross-origin requests for MVP."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/health",
            headers={"Origin": "http://localhost:3000"},
        )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") in (
        "*",
        "http://localhost:3000",
    )


async def test_openapi_schema_accessible() -> None:
    """Test OpenAPI schema endpoint is served properly."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"]
    assert "/health" in schema["paths"]
