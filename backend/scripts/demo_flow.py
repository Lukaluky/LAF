"""Runs the whole flow against a running stack and prints every step.

    docker compose up -d --build
    python backend/scripts/demo_flow.py [API_URL] [OWNER_STUDENT_ID]

Then open Mailpit (http://localhost:8025) to see the emails sent through RabbitMQ.
"""
import json
import sys
import time

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OWNER_ID = sys.argv[2] if len(sys.argv) > 2 else "220107143"
FINDER_ID = "220107137"
PASSWORD = "password123"
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360f8cfc0f01f0005000201e5273de30000000049454e44ae426082")


def step(title: str, r: httpx.Response) -> dict:
    print(f"\n== {title}\n{r.request.method} {r.request.url.path} -> {r.status_code}")
    data = r.json()
    print(json.dumps(data, indent=2, ensure_ascii=False)[:1500])
    return data


def auth(c: httpx.Client, student_id: str, password: str = PASSWORD) -> dict:
    r = c.post("/auth/login", json={"student_id": student_id, "password": password})
    if r.status_code == 401 and student_id.isdigit():
        r = c.post("/auth/register", json={"student_id": student_id, "full_name": f"Student {student_id}",
                                           "password": password})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


with httpx.Client(base_url=BASE, timeout=10) as c:
    finder, owner, staff = auth(c, FINDER_ID), auth(c, OWNER_ID), auth(c, "staff", "staff12345")

    item = step("1. Finder reports a student card with the owner's ID", c.post("/items", headers=finder, json={
        "title": "Student card", "category": "documents", "location_found": "Block F, room 105",
        "found_on": time.strftime("%Y-%m-%d"), "private_details": "Photo of a student with glasses",
        "owner_student_id": OWNER_ID}))
    step("2. Finder attaches a photo (stored in MinIO)", c.post(
        f"/items/{item['id']}/photos", headers=finder, files={"file": ("card.png", PNG, "image/png")}))
    step("3. Owner sees it under 'found for me'", c.get("/items/for-me", headers=owner))
    claim = step("4. Owner submits a claim", c.post(f"/items/{item['id']}/claims", headers=owner,
                 json={"proof": "It is my card, I wear glasses in the photo"}))
    step("5. Owner tries to approve own claim (denied, audited)", c.post(f"/claims/{claim['id']}/approve", headers=owner))
    step("6. Staff approves the claim", c.post(f"/claims/{claim['id']}/approve", headers=staff))
    step("7. Audit log", c.get("/audit", headers=staff))

print(f"\nEmails to {OWNER_ID}@stu.sdu.edu.kz and staff: http://localhost:8025")
