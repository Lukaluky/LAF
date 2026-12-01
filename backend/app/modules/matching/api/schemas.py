from pydantic import BaseModel

from app.modules.items.api.schemas import ItemPublicOut


class MatchOut(BaseModel):
    """Public view only: a suggestion never contains private details (QA2)."""

    score: float
    matched_on: list[str]
    item: ItemPublicOut
