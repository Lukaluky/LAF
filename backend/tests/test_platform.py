"""Cross-cutting behaviour: login throttling, health checks, metrics, request ids, config safety."""
import pytest
from sqlalchemy.exc import OperationalError

from app.modules.identity.infrastructure.throttle import InMemoryLoginThrottle
from app.shared.config import Settings
from tests.conftest import register

ITEM = {"title": "Umbrella", "category": "other", "location_found": "Canteen",
        "found_on": "2026-11-01", "private_details": "Green handle"}


def test_login_is_throttled_after_repeated_failures(client):
    register(client, "220107143", "correct-password")
    wrong = {"student_id": "220107143", "password": "guess"}
    assert [client.post("/auth/login", json=wrong).status_code for _ in range(5)] == [401] * 5

    assert client.post("/auth/login", json=wrong).status_code == 429
    right = {"student_id": "220107143", "password": "correct-password"}
    assert client.post("/auth/login", json=right).status_code == 429


def test_throttle_window_expires_and_success_resets():
    now = [0.0]
    throttle = InMemoryLoginThrottle(max_failures=2, window_seconds=60, clock=lambda: now[0])
    throttle.failure("k")
    throttle.failure("k")
    assert throttle.is_blocked("k")
    now[0] = 61
    assert not throttle.is_blocked("k")
    throttle.failure("k")
    throttle.reset("k")
    assert not throttle.is_blocked("k")


def test_health_ready_and_metrics(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").json()["database"] == "ok"
    client.post("/auth/login", json={"student_id": "nobody", "password": "x"})

    metrics = client.get("/metrics").text
    assert 'laf_auth_failures_total{reason="unknown_user"}' in metrics
    assert 'laf_http_requests_total{method="POST",route="/auth/login",status="401"}' in metrics


def test_ready_returns_503_when_database_is_down(client, monkeypatch):
    def broken():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr(client.app.state, "session_factory", broken)
    r = client.get("/ready")
    assert r.status_code == 503 and r.json()["database"] == "down"


def test_request_id_is_returned_and_propagated(client):
    assert len(client.get("/health").headers["x-request-id"]) == 16
    assert client.get("/health", headers={"X-Request-ID": "abc123"}).headers["x-request-id"] == "abc123"


def test_search_is_paginated(client):
    headers = register(client, "220107137")
    for i in range(5):
        client.post("/items", json={**ITEM, "title": f"Umbrella {i}"}, headers=headers)
    first = client.get("/items?limit=2", headers=headers).json()
    rest = client.get("/items?limit=10&offset=2", headers=headers).json()
    assert len(first) == 2 and len(rest) == 3
    assert not {i["id"] for i in first} & {i["id"] for i in rest}
    assert client.get("/items?limit=1000", headers=headers).status_code == 422


@pytest.mark.parametrize("overrides", [
    {"jwt_secret": "dev-only-secret-do-not-use-in-production"},
    {"jwt_secret": "short"},
    {"jwt_secret": "x" * 40, "staff_password": "staff12345"},
])
def test_production_refuses_unsafe_secrets(overrides):
    with pytest.raises(RuntimeError):
        Settings(environment="production", **overrides).check_production_secrets()


def test_production_accepts_real_secrets():
    Settings(environment="production", jwt_secret="x" * 40, staff_password="a-real-one").check_production_secrets()
