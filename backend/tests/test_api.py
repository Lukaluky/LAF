"""End-to-end tests through HTTP with an in-memory SQLite database and fake photo storage."""
import uuid

import pytest
from sqlalchemy import select

from app.shared.events import ITEM_OWNER_IDENTIFIED, OutboxRow
from tests.conftest import login, register

ITEM = {"title": "Black backpack", "category": "bags", "location_found": "Library",
        "found_on": "2026-11-01", "private_details": "Blue notebook with initials A.K."}
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100


@pytest.fixture
def users(client):
    return {"finder": register(client, "220107137"), "owner": register(client, "220107143"),
            "staff": login(client, "staff", "staff12345")}


def _outbox(client) -> list[OutboxRow]:
    with client.app.state.session_factory() as s:
        return list(s.scalars(select(OutboxRow).order_by(OutboxRow.id)))


def test_full_flow_over_http(client, users):
    item = client.post("/items", json=ITEM, headers=users["finder"]).json()
    uuid.UUID(item["id"])

    public = client.get(f"/items/{item['id']}", headers=users["owner"]).json()
    assert "private_details" not in public

    claim = client.post(f"/items/{item['id']}/claims", headers=users["owner"],
                        json={"proof": "Blue notebook inside, initials A.K."}).json()
    assert claim["status"] == "PENDING" and claim["item_title"] == "Black backpack"

    queue = client.get("/claims?status=PENDING", headers=users["staff"]).json()
    assert queue[0]["item_private_details"] == ITEM["private_details"]

    r = client.post(f"/claims/{claim['id']}/approve", headers=users["staff"])
    assert r.status_code == 200 and r.json()["status"] == "APPROVED"

    staff_view = client.get(f"/items/{item['id']}", headers=users["staff"]).json()
    assert staff_view["status"] == "RETURNED" and staff_view["returned_to"] == "220107143"
    assert client.get("/items", headers=users["owner"]).json() == []
    assert [c["status"] for c in client.get("/claims/mine", headers=users["owner"]).json()] == ["APPROVED"]
    assert [e.event_type for e in _outbox(client)] == ["item.reported", "claim.submitted", "claim.approved"]


def test_owner_student_id_writes_event_to_outbox_in_same_transaction(client, users):
    item = client.post("/items", json={**ITEM, "owner_student_id": "220107143"},
                       headers=users["finder"]).json()
    assert item["owner_student_id"] == "220107143"

    [reported, event] = _outbox(client)
    assert reported.event_type == "item.reported"
    assert event.event_type == ITEM_OWNER_IDENTIFIED and event.published_at is None
    assert event.payload["owner_student_id"] == "220107143" and event.payload["item_id"] == item["id"]

    for_me = client.get("/items/for-me", headers=users["owner"]).json()
    assert [i["id"] for i in for_me] == [item["id"]] and for_me[0]["for_you"] is True
    assert "owner_student_id" not in for_me[0]


def test_denied_approve_returns_403_and_audit_row_survives(client, users):
    item = client.post("/items", json=ITEM, headers=users["finder"]).json()
    claim = client.post(f"/items/{item['id']}/claims", headers=users["owner"],
                        json={"proof": "Blue notebook inside, initials A.K."}).json()

    assert client.post(f"/claims/{claim['id']}/approve", headers=users["owner"]).status_code == 403

    audit = client.get("/audit", headers=users["staff"]).json()
    assert [(a["actor_id"], a["outcome"]) for a in audit] == [("220107143", "denied")]
    assert client.get(f"/items/{item['id']}", headers=users["owner"]).json()["status"] == "CLAIM_PENDING"


def test_photo_upload(client, users):
    item = client.post("/items", json=ITEM, headers=users["finder"]).json()
    url = f"/items/{item['id']}/photos"

    r = client.post(url, headers=users["finder"], files={"file": ("a.png", PNG, "image/png")})
    assert r.status_code == 201 and r.json()["url"].startswith("data:image/png")
    assert client.post(url, headers=users["owner"],
                       files={"file": ("a.png", PNG, "image/png")}).status_code == 403
    assert client.post(url, headers=users["finder"],
                       files={"file": ("a.txt", b"hi", "text/plain")}).status_code == 409
    assert len(client.get(f"/items/{item['id']}", headers=users["owner"]).json()["photo_urls"]) == 1


def test_invalid_input_and_missing_identity(client, users):
    assert client.post("/items", json=ITEM).status_code == 401
    assert client.post("/items", json=ITEM, headers={"Authorization": "Bearer junk"}).status_code == 401
    assert client.post("/items", json={**ITEM, "title": ""}, headers=users["finder"]).status_code == 422
    assert client.post("/items", json={**ITEM, "owner_student_id": "abc"},
                       headers=users["finder"]).status_code == 422
    assert client.post("/items", json={**ITEM, "found_on": "2999-01-01"},
                       headers=users["finder"]).status_code == 409
    assert client.post(f"/items/{uuid.uuid4()}/claims", headers=users["owner"],
                       json={"proof": "Something long enough"}).status_code == 404
