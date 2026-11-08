"""End-to-end test through HTTP with a real (in-memory SQLite) database. No external services."""
import pytest
from fastapi.testclient import TestClient

from app.main import create_app

FINDER = {"X-User-Id": "finder-1"}
OWNER = {"X-User-Id": "owner-1"}
STAFF = {"X-User-Id": "staff-1", "X-User-Role": "staff"}
ITEM = {"title": "Black backpack", "category": "bags", "location_found": "Library",
        "found_on": "2026-11-01", "private_details": "Blue notebook with initials A.K."}


@pytest.fixture
def client():
    return TestClient(create_app("sqlite://"))


def test_full_flow_over_http(client):
    item = client.post("/items", json=ITEM, headers=FINDER).json()
    assert "private_details" not in item  # QA2: hidden from non-staff

    claim = client.post(f"/items/{item['id']}/claims", headers=OWNER,
                        json={"proof": "Blue notebook inside, initials A.K."}).json()
    assert claim["status"] == "PENDING"

    r = client.post(f"/claims/{claim['id']}/approve", headers=STAFF)
    assert r.status_code == 200 and r.json()["status"] == "APPROVED"

    staff_view = client.get(f"/items/{item['id']}", headers=STAFF).json()
    assert staff_view["status"] == "RETURNED" and staff_view["returned_to"] == "owner-1"
    assert client.get("/items", headers=OWNER).json() == []  # no longer listed


def test_denied_approve_returns_403_and_audit_row_survives(client):
    item = client.post("/items", json=ITEM, headers=FINDER).json()
    claim = client.post(f"/items/{item['id']}/claims", headers=OWNER,
                        json={"proof": "Blue notebook inside, initials A.K."}).json()

    r = client.post(f"/claims/{claim['id']}/approve", headers=OWNER)
    assert r.status_code == 403

    audit = client.get("/audit", headers=STAFF).json()
    assert [(a["actor_id"], a["outcome"]) for a in audit] == [("owner-1", "denied")]
    assert client.get(f"/items/{item['id']}", headers=OWNER).json()["status"] == "CLAIM_PENDING"


def test_invalid_input_and_missing_identity(client):
    assert client.post("/items", json=ITEM).status_code == 401           # no SSO identity
    bad = {**ITEM, "title": ""}
    assert client.post("/items", json=bad, headers=FINDER).status_code == 422
    future = {**ITEM, "found_on": "2999-01-01"}
    assert client.post("/items", json=future, headers=FINDER).status_code == 409
    assert client.post("/items/999/claims", headers=OWNER,
                       json={"proof": "Something long enough"}).status_code == 404
