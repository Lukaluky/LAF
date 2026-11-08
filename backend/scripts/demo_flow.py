"""Runs the whole user flow against a running API and prints every step.

    uvicorn app.main:app            # terminal 1
    python scripts/demo_flow.py     # terminal 2
"""
import json
import sys

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
FINDER = {"X-User-Id": "220107137"}                       # student who found the item
OWNER = {"X-User-Id": "200107052"}                        # student who lost it
STAFF = {"X-User-Id": "desk-library", "X-User-Role": "staff"}


def step(title: str, r: httpx.Response) -> dict:
    print(f"\n== {title}\n{r.request.method} {r.request.url.path} -> {r.status_code}")
    print(json.dumps(r.json(), indent=2, ensure_ascii=False))
    return r.json()


with httpx.Client(base_url=BASE) as c:
    item = step("1. Finder reports a found item", c.post("/items", headers=FINDER, json={
        "title": "Black backpack", "category": "bags", "location_found": "Library, 2nd floor",
        "found_on": "2026-11-01", "private_details": "Blue notebook with initials A.K. inside"}))
    step("2. Owner searches 'backpack' (private details hidden)", c.get("/items", params={"q": "backpack"}, headers=OWNER))
    claim = step("3. Owner submits a claim", c.post(f"/items/{item['id']}/claims", headers=OWNER,
                 json={"proof": "There is a blue notebook inside with my initials A.K."}))
    step("4. Owner tries to approve own claim (denied)", c.post(f"/claims/{claim['id']}/approve", headers=OWNER))
    step("5. Staff approves the claim and records handover", c.post(f"/claims/{claim['id']}/approve", headers=STAFF))
    step("6. Item as seen by staff", c.get(f"/items/{item['id']}", headers=STAFF))
    step("7. Audit log", c.get("/audit", headers=STAFF))
