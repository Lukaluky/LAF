import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base


class ItemRow(Base):
    __tablename__ = "items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(40), index=True)
    location_found: Mapped[str] = mapped_column(String(120))
    found_on: Mapped[date] = mapped_column(Date)
    private_details: Mapped[str] = mapped_column(Text)
    finder_id: Mapped[str] = mapped_column(String(64), index=True)
    owner_student_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    returned_to: Mapped[str | None] = mapped_column(String(64), nullable=True)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    photos: Mapped[list["ItemPhotoRow"]] = relationship(order_by="ItemPhotoRow.created_at",
                                                        lazy="selectin")


class ItemPhotoRow(Base):
    __tablename__ = "item_photos"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("items.id"), index=True)
    object_key: Mapped[str] = mapped_column(String(200))
    content_type: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
