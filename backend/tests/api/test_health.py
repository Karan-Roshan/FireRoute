"""Health endpoint contract.

The React client already depends on this exact shape, so these tests pin the
envelope as much as the status code.
"""


def test_ping_returns_pong(client):
    response = client.get("/api/v1/health/ping")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"] == "pong"
    assert "timestamp" in body


def test_health_reports_service_and_database_up(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["message"] == "Service health retrieved"

    data = body["data"]
    assert data["status"] == "UP"
    assert data["database"] == "UP"
    assert data["service"] == "route-optimizer"
    assert set(data) == {"service", "status", "database", "profile", "version", "uptime"}


def test_unknown_path_returns_404_in_the_error_envelope(client):
    response = client.get("/api/v1/nope")

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["status"] == 404
    assert body["error"] == "Not Found"
    assert body["path"] == "/api/v1/nope"


def test_wrong_method_returns_405(client):
    response = client.post("/api/v1/health/ping")

    assert response.status_code == 405
    assert response.json()["success"] is False


def test_cors_allows_the_frontend_origin(client):
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.headers["access-control-allow-credentials"] == "true"


def test_cors_allows_a_loopback_origin_on_any_port(client):
    """Vite moves to 5174 when 5173 is taken; that must not break the dev setup."""
    for origin in ["http://localhost:5174", "http://127.0.0.1:5173"]:
        response = client.options(
            "/api/v1/health",
            headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
        )

        assert response.status_code == 200, origin
        assert response.headers["access-control-allow-origin"] == origin


def test_cors_rejects_an_unlisted_origin(client):
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert "access-control-allow-origin" not in response.headers
