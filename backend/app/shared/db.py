"""Database engine, declarative base and the per-request transaction."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.shared.errors import PermissionDenied


class Base(DeclarativeBase):
    pass


def load_models() -> None:
    from app.modules.audit.infrastructure import tables as _a  # noqa: F401
    from app.modules.claims.infrastructure import tables as _c  # noqa: F401
    from app.modules.identity.infrastructure import tables as _u  # noqa: F401
    from app.modules.items.infrastructure import tables as _i  # noqa: F401
    from app.modules.notifications.infrastructure import inbox as _n  # noqa: F401
    from app.shared import events as _e  # noqa: F401


def make_session_factory(database_url: str, create_schema: bool | None = None) -> sessionmaker[Session]:
    """SQLite (tests, quick local run) gets tables from create_all; PostgreSQL is migrated by Alembic."""
    kwargs: dict = {"pool_pre_ping": True}
    is_sqlite = database_url.startswith("sqlite")
    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
        if database_url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
    else:
        kwargs.update(pool_size=10, max_overflow=10)
    engine = create_engine(database_url, **kwargs)
    load_models()
    if is_sqlite if create_schema is None else create_schema:
        Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    """One transaction per request.

    Committed on success and on PermissionDenied: the audit row for a denied attempt
    is written in the same transaction and must survive (QA2).
    """
    session = factory()
    try:
        yield session
        session.commit()
    except PermissionDenied:
        session.commit()
        raise
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
