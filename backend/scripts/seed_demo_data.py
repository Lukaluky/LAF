"""Fills a running system with realistic demo data through the public API.

    docker compose up -d --build --wait
    python backend/scripts/seed_demo_data.py

Everything goes through the same endpoints as the web app, so business rules, the audit log, outbox events,
RabbitMQ and emails are exercised as well. Running it twice does not duplicate data.
All demo students use the password "password123".
"""
import argparse
import os
import struct
import sys
import zlib
from datetime import date, timedelta

import httpx

PASSWORD = "password123"

STUDENTS = {
    "220107143": "Bulatkan Lukman",
    "220107137": "Turuunbyek Nuralibyek",
    "200107052": "Sanzharyk Sayat",
    "230107061": "Issabek",
    "220107101": "Aruzhan Sadykova",
    "220107102": "Daniyar Omarov",
    "220107103": "Aigerim Bekova",
    "220107104": "Nursultan Zhaksybekov",
    "220107105": "Madina Tulegenova",
    "220107106": "Alikhan Serikbayev",
    "220107107": "Dana Kenzhebayeva",
    "220107108": "Yerlan Mukhamedov",
}

COLORS = {
    "documents": (31, 95, 168), "electronics": (60, 60, 70), "bags": (180, 70, 40), "keys": (200, 160, 30),
    "clothing": (90, 130, 60), "wallets": (110, 70, 40), "books": (150, 40, 90), "other": (120, 120, 140),
}

# (finder, title, category, location, days ago, private details, owner student id or None)
ITEMS = [
    ("220107101", "Student card", "documents", "Block F, room 105", 1, "Photo with glasses, valid until 2027", "220107143"),
    ("220107102", "Black Nike backpack", "bags", "Library, 2nd floor", 2, "Calculus notebook and a blue pencil case inside", None),
    ("220107103", "AirPods Pro case", "electronics", "Canteen, table near the window", 3, "Engraving 'D.O.' on the back", None),
    ("220107104", "Keys with red keychain", "keys", "Sports hall entrance", 4, "Three keys and a small Eiffel tower", None),
    ("220107105", "Grey hoodie SDU", "clothing", "Lecture hall A-201", 5, "Size M, ink stain on the left sleeve", None),
    ("220107106", "Brown leather wallet", "wallets", "Bus stop near main gate", 6, "Kaspi card ending 4412, 2000 tenge", "220107102"),
    ("220107107", "Physics textbook (Halliday)", "books", "Library reading room", 7, "Name 'A. Bekova' on the first page", "220107103"),
    ("220107108", "Samsung charger 25W", "electronics", "Block C, computer lab C-302", 8, "White cable with a black tape mark", None),
    ("220107143", "Blue water bottle", "other", "Gym, locker room", 9, "Sticker of a cat on the cap", None),
    ("220107137", "Passport cover with ID card", "documents", "Dormitory reception", 10, "ID card of a girl born in 2004", "220107105"),
    ("200107052", "Lenovo laptop", "electronics", "Block E, room 210", 12, "Sticker 'Hello World' near the touchpad", "220107106"),
    ("230107061", "Black umbrella", "other", "Main building entrance", 14, "Broken spoke on one side", None),
    ("220107101", "Casio scientific calculator", "electronics", "Exam hall B-101", 16, "Initials 'Y.M.' scratched on the back", None),
    ("220107102", "Silver ring", "other", "Canteen, washroom", 18, "Engraving inside: 'A+D'", None),
    ("220107103", "Green scarf", "clothing", "Library entrance", 20, "Hand-knitted, label 'Almaty'", None),
    ("220107104", "Car keys Toyota", "keys", "Parking lot P2", 22, "Toyota key with a gym membership tag", "220107108"),
    ("220107105", "Pink pencil case", "other", "Lecture hall A-105", 25, "Three highlighters and a USB stick", None),
    ("220107106", "Headphones JBL", "electronics", "Block D, corridor", 30, "Left ear cushion is torn", None),
    ("220107107", "Black jacket", "clothing", "Cinema hall after the event", 35, "Size L, metro card in the pocket", None),
    ("220107108", "English grammar book", "books", "Block F, room 210", 40, "Notes in pencil, name 'Dana'", "220107107"),
]

# (item title, claimant, proof, decision) decision: approve / reject / pending
CLAIMS = [
    ("Student card", "220107143", "It is my student card, I wear glasses in the photo", "approve"),
    ("Brown leather wallet", "220107102", "My wallet, Kaspi card ends with 4412 and there was 2000 tenge", "approve"),
    ("Physics textbook (Halliday)", "220107103", "My Halliday book, my name A. Bekova is on the first page", "approve"),
    ("Car keys Toyota", "220107108", "Toyota key with my gym membership tag attached", "approve"),
    ("English grammar book", "220107107", "My grammar book with pencil notes, my name is Dana", "approve"),
    ("Black Nike backpack", "220107104", "I lost a black backpack with some books inside", "reject"),
    ("Black Nike backpack", "220107105", "Calculus notebook and a blue pencil case are inside", "pending"),
    ("AirPods Pro case", "220107102", "My AirPods, there is an engraving D.O. on the back", "pending"),
    ("Lenovo laptop", "220107106", "My Lenovo laptop with a Hello World sticker near the touchpad", "pending"),
    ("Keys with red keychain", "220107101", "These are my keys, I think they had a keychain", "reject"),
]


def png(rgb: tuple[int, int, int], w: int = 240, h: int = 180) -> bytes:
    r, g, b = rgb
    rows = b"".join(
        b"\x00" + b"".join(bytes((min(255, r + (x + y) // 6), min(255, g + x // 8), min(255, b + y // 6))) for x in range(w))
        for y in range(h))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def env_value(key: str) -> str | None:
    for path in (".env", "../.env", "../../.env"):
        if os.path.exists(path):
            for line in open(path, encoding="utf-8"):
                if line.startswith(f"{key}="):
                    return line.split("=", 1)[1].strip()
    return os.getenv(key)


def login(c: httpx.Client, student_id: str, password: str, name: str | None = None) -> dict:
    if name:
        r = c.post("/auth/register", json={"student_id": student_id, "full_name": name, "password": password})
        if r.status_code not in (201, 409):
            r.raise_for_status()
    r = c.post("/auth/login", json={"student_id": student_id, "password": password})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://localhost:8080/api")
    p.add_argument("--staff-id", default=env_value("LAF_STAFF_ID") or "staff")
    p.add_argument("--staff-password", default=env_value("LAF_STAFF_PASSWORD"))
    a = p.parse_args()
    if not a.staff_password:
        raise SystemExit("Pass --staff-password or set LAF_STAFF_PASSWORD in .env")

    with httpx.Client(base_url=a.base, timeout=20) as c:
        tokens = {sid: login(c, sid, PASSWORD, name) for sid, name in STUDENTS.items()}
        staff = login(c, a.staff_id, a.staff_password)
        print(f"accounts: {len(tokens)} students + staff '{a.staff_id}'")

        existing = {i["title"]: i for i in c.get("/items/reported", headers=tokens["220107101"]).json()}
        if "Student card" in existing:
            print("demo data already present, nothing to do")
            return

        ids: dict[str, str] = {}
        for finder, title, category, location, days, private, owner in ITEMS:
            item = c.post("/items", headers=tokens[finder], json={
                "title": title, "category": category, "location_found": location,
                "found_on": (date.today() - timedelta(days=days)).isoformat(),
                "private_details": private, "owner_student_id": owner}).raise_for_status().json()
            ids[title] = item["id"]
            c.post(f"/items/{item['id']}/photos", headers=tokens[finder],
                   files={"file": (f"{category}.png", png(COLORS[category]), "image/png")}).raise_for_status()
        print(f"items: {len(ids)} with photos, {sum(1 for i in ITEMS if i[6])} with a known owner (emails queued)")

        counts = {"approve": 0, "reject": 0, "pending": 0}
        for title, claimant, proof, decision in CLAIMS:
            claim = c.post(f"/items/{ids[title]}/claims", headers=tokens[claimant], json={"proof": proof}).raise_for_status().json()
            if decision == "approve":
                c.post(f"/claims/{claim['id']}/approve", headers=staff).raise_for_status()
            elif decision == "reject":
                c.post(f"/claims/{claim['id']}/reject", headers=staff,
                       json={"reason": "The description does not match the private details"}).raise_for_status()
            counts[decision] += 1
        print(f"claims: {counts['approve']} approved, {counts['reject']} rejected, {counts['pending']} pending")

        denied = c.post(f"/claims/{claim['id']}/approve", headers=tokens["220107143"])
        print(f"denied attempt for the audit log: student approves a claim -> {denied.status_code}")

    print(f"\nDone. Web app: {a.base.removesuffix('/api')}  (students: any ID above, password '{PASSWORD}')")


if __name__ == "__main__":
    main()
