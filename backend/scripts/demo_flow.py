"""End-to-end check of the running system: every step goes through the web server (nginx -> API),
then the script checks MinIO photos and the emails that went through RabbitMQ to Mailpit.

    docker compose up -d --build
    python backend/scripts/demo_flow.py

Options: --base http://localhost:8080/api  --mailpit http://localhost:8025  --staff-password <LAF_STAFF_PASSWORD>
"""
import argparse
import base64
import json
import os
import random
import sys
import time
from datetime import date

import httpx

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://localhost:8080/api")
    p.add_argument("--mailpit", default="http://localhost:8025")
    p.add_argument("--staff-id", default=os.getenv("LAF_STAFF_ID", "staff"))
    p.add_argument("--staff-password", default=os.getenv("LAF_STAFF_PASSWORD") or _env_file("LAF_STAFF_PASSWORD"))
    p.add_argument("--owner", default="220107143")
    return p.parse_args()


def _env_file(key: str) -> str | None:
    for path in (".env", "../.env", "../../.env"):
        if os.path.exists(path):
            for line in open(path, encoding="utf-8"):
                if line.startswith(f"{key}="):
                    return line.split("=", 1)[1].strip()
    return None


def step(n: int, title: str, r: httpx.Response, expect: int = 200):
    ok = r.status_code == expect
    print(f"[{'OK' if ok else 'FAIL'}] {n:>2}. {title}: {r.request.method} {r.request.url.path} -> {r.status_code}")
    if not ok:
        print("      ", r.text[:300])
        sys.exit(1)
    return r.json() if "json" in r.headers.get("content-type", "") else r.text


def account(c: httpx.Client, student_id: str, password: str = "password123") -> dict:
    r = c.post("/auth/register", json={"student_id": student_id, "full_name": f"Student {student_id}", "password": password})
    if r.status_code == 409:
        r = c.post("/auth/login", json={"student_id": student_id, "password": password})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def wait_for_mail(mailpit: str, to: str, *parts: str, timeout: float = 30) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        msgs = httpx.get(f"{mailpit}/api/v1/search", params={"query": f"to:{to}"}).json()["messages"]
        hit = next((m for m in msgs if all(p in m["Subject"] for p in parts)), None)
        if hit:
            return hit
        time.sleep(1)
    raise SystemExit(f"[FAIL] no email to {to} with {parts} within {timeout}s")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    a = parse_args()
    if not a.staff_password:
        raise SystemExit("Pass --staff-password or set LAF_STAFF_PASSWORD (see .env)")
    finder_id = f"2{random.randint(10**7, 10**8 - 1)}"
    title = f"Student card #{random.randint(1000, 9999)}"

    with httpx.Client(base_url=a.base, timeout=15) as c:
        step(1, "API is ready (through nginx)", c.get("/ready"))
        finder, owner = account(c, finder_id), account(c, a.owner)
        staff = {"Authorization": "Bearer " + step(2, "staff logs in", c.post(
            "/auth/login", json={"student_id": a.staff_id, "password": a.staff_password}))["access_token"]}

        item = step(3, f"finder {finder_id} reports '{title}' for owner {a.owner}", c.post("/items", headers=finder, json={
            "title": title, "category": "documents", "location_found": "Block F, room 105",
            "found_on": date.today().isoformat(), "private_details": "Photo with glasses, valid until 2027",
            "owner_student_id": a.owner}), 201)
        photo = step(4, "finder uploads a photo to MinIO", c.post(
            f"/items/{item['id']}/photos", headers=finder, files={"file": ("card.png", PNG, "image/png")}), 201)
        img = httpx.get(photo["url"])
        print(f"[{'OK' if img.status_code == 200 else 'FAIL'}]  5. browser loads the photo by presigned URL -> {img.status_code} {img.headers.get('content-type')}")

        step(6, "a fake image is rejected", c.post(f"/items/{item['id']}/photos", headers=finder,
                                                    files={"file": ("x.png", b"not an image", "image/png")}), 409)
        public = step(7, "owner sees the item, private details hidden", c.get(f"/items/{item['id']}", headers=owner))
        assert "private_details" not in public and public["for_you"]
        matches = step(8, "owner asks for match suggestions", c.get("/matches", headers=owner, params={"keywords": "student card"}))
        assert any(m["item"]["id"] == item["id"] for m in matches)

        claim = step(9, "owner submits a claim", c.post(f"/items/{item['id']}/claims", headers=owner,
                                                         json={"proof": "My card, I wear glasses in the photo"}), 201)
        step(10, "owner tries to approve own claim (denied and audited)", c.post(f"/claims/{claim['id']}/approve", headers=owner), 403)
        step(11, "staff approves the claim", c.post(f"/claims/{claim['id']}/approve", headers=staff))
        today = date.today()
        report = step(12, "staff opens the monthly report", c.get("/reports/monthly", headers=staff,
                                                                  params={"year": today.year, "month": today.month}))
        print(f"       report: {report['items_reported']} reported, {report['items_returned']} returned")
        audit = step(13, "staff reads the audit log", c.get("/audit", headers=staff))
        assert any(e["outcome"] == "denied" and e["target"] == f"claim:{claim['id']}" for e in audit)

    to = f"{a.owner}@stu.sdu.edu.kz"
    found = wait_for_mail(a.mailpit, to, "may have been found", title)
    print(f"[OK] 14. email via outbox -> RabbitMQ -> notifier -> SMTP: '{found['Subject']}'")
    approved = wait_for_mail(a.mailpit, to, "claim approved", title)
    print(f"[OK] 15. claim decision email: '{approved['Subject']}'")
    print(f"\nAll checks passed. Mailbox: {a.mailpit}  ·  Web app: {a.base.removesuffix('/api')}")


if __name__ == "__main__":
    main()
