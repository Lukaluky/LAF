"""The request transaction must be committed before the response is sent.

Otherwise a client that gets 201 and immediately sends the next request (register -> login,
create item -> upload photo) may not see its own data yet.
"""
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.main import create_app
from app.modules.items.infrastructure.photo_storage import InMemoryPhotoStorage


def test_commit_happens_before_the_response_is_sent():
    app = create_app("sqlite://", InMemoryPhotoStorage())
    order: list[str] = []
    event.listen(app.state.session_factory, "after_commit", lambda _: order.append("commit"))

    async def recording(scope, receive, send):
        async def tracking_send(message):
            if message["type"] == "http.response.start":
                order.append("response")
            await send(message)
        await app(scope, receive, tracking_send)

    with TestClient(app):
        order.clear()
        client = TestClient(recording)
        r = client.post("/auth/register", json={"student_id": "220107143", "full_name": "Test", "password": "password123"})

    assert r.status_code == 201
    assert order[:2] == ["commit", "response"]
