"""Turns domain events from RabbitMQ into emails (FR4, FR5)."""
from collections.abc import Callable
from typing import Any

from app.modules.notifications.domain.email import Email
from app.shared.config import Settings
from app.shared.events import (CLAIM_APPROVED, CLAIM_REJECTED, CLAIM_SUBMITTED,
                               ITEM_OWNER_IDENTIFIED, ITEM_REPORTED)


def student_email(student_id: str, s: Settings) -> str:
    return f"{student_id}@{s.email_domain}"


def _owner_identified(p: dict[str, Any], s: Settings) -> Email:
    return Email(
        to=student_email(p["owner_student_id"], s),
        subject=f"FoundIt: your item may have been found — {p['title']}",
        body=(f"Hello!\n\nSomeone found an item that seems to belong to you "
              f"(student ID {p['owner_student_id']}).\n\n"
              f"Item: {p['title']}\nFound at: {p['location_found']}\nFound on: {p['found_on']}\n\n"
              f"Open it and submit a claim: {s.public_url}/items/{p['item_id']}\n\n"
              f"Bring your student card to the lost-and-found desk to pick it up.\n— FoundIt"),
    )


def _item_reported(p: dict[str, Any], s: Settings) -> Email:
    return Email(
        to=s.staff_email if p["finder_is_staff"] else student_email(p["finder_id"], s),
        subject=f"FoundIt: found item registered — {p['title']}",
        body=(f"Hello!\n\nThank you. The item you found is now registered.\n\n"
              f"Item: {p['title']}\nDetails: {s.public_url}/items/{p['item_id']}\n— FoundIt"),
    )


def _claim_submitted(p: dict[str, Any], s: Settings) -> Email:
    return Email(
        to=s.staff_email,
        subject=f"FoundIt: new claim to verify — {p['item_title']}",
        body=f"Student {p['claimant_id']} claimed '{p['item_title']}'.\nReview it: {s.public_url}/staff\n",
    )


def _claim_approved(p: dict[str, Any], s: Settings) -> Email:
    return Email(
        to=student_email(p["claimant_id"], s),
        subject=f"FoundIt: claim approved — {p['item_title']}",
        body=f"Your claim for '{p['item_title']}' was approved and the item was handed over to you.\n— FoundIt",
    )


def _claim_rejected(p: dict[str, Any], s: Settings) -> Email:
    return Email(
        to=student_email(p["claimant_id"], s),
        subject=f"FoundIt: claim rejected — {p['item_title']}",
        body=f"Your claim for '{p['item_title']}' was rejected.\nReason: {p.get('reason', '-')}\n— FoundIt",
    )


TEMPLATES: dict[str, Callable[[dict[str, Any], Settings], Email]] = {
    ITEM_REPORTED: _item_reported,
    ITEM_OWNER_IDENTIFIED: _owner_identified,
    CLAIM_SUBMITTED: _claim_submitted,
    CLAIM_APPROVED: _claim_approved,
    CLAIM_REJECTED: _claim_rejected,
}


def build_email(event_type: str, payload: dict[str, Any], s: Settings) -> Email | None:
    template = TEMPLATES.get(event_type)
    return template(payload, s) if template else None
