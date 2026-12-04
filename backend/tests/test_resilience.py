"""Failure cases against the real SQLAlchemy repositories (in-memory SQLite)."""
import pytest
from sqlalchemy import select

from app.shared.events import OutboxPublisher, OutboxRow
from tests.conftest import login, register

ITEM = {"title": "Black backpack", "category": "bags", "location_found": "Library",
        "found_on": "2026-11-01", "private_details": "Blue notebook with initials A.K."}
PROOF = {"proof": "Blue notebook inside, initials A.K."}


@pytest.fixture
def setup(client):
    finder, owner = register(client, "220107137"), register(client, "220107143")
    item = client.post("/items", json=ITEM, headers=finder).json()
    return item["id"], owner, login(client, "staff", "staff12345")


def test_failed_event_write_leaves_no_partial_claim(client, setup, monkeypatch):
    """The item status is changed and the claim inserted before the event is written.
    If writing the event fails, the whole transaction must roll back."""
    item_id, owner, staff = setup

    def broken(self, event_type, payload):
        raise RuntimeError("outbox write failed")

    with monkeypatch.context() as m:
        m.setattr(OutboxPublisher, "publish", broken)
        with pytest.raises(RuntimeError):
            client.post(f"/items/{item_id}/claims", headers=owner, json=PROOF)

    assert client.get(f"/items/{item_id}", headers=staff).json()["status"] == "AVAILABLE"
    assert client.get("/claims", headers=staff).json() == []
    # the system recovered: the same request now succeeds
    assert client.post(f"/items/{item_id}/claims", headers=owner, json=PROOF).status_code == 201


def test_repeated_claim_request_does_not_create_a_second_claim(client, setup):
    item_id, owner, staff = setup
    url = f"/items/{item_id}/claims"

    assert client.post(url, headers=owner, json=PROOF).status_code == 201
    assert client.post(url, headers=owner, json=PROOF).status_code == 409

    assert len(client.get("/claims", headers=staff).json()) == 1
    with client.app.state.session_factory() as s:
        assert [e.event_type for e in s.scalars(select(OutboxRow))] == ["item.reported", "claim.submitted"]
