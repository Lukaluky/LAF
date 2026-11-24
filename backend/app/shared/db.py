"""Database engine, declarative base and the per-request transaction."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.shared.errors import PermissionDenied


class Base(DeclarativeBase):
    pass


def make_session_factory(database_url: str) -> sessionmaker[Session]:
    kwargs: dict = {}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if database_url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool  # one shared in-memory DB for tests
    engine = create_engine(database_url, **kwargs)
    # Import table definitions so create_all knows them.
    from app.modules.audit.infrastructure import tables as _a  # noqa: F401
    from app.modules.claims.infrastructure import tables as _c  # noqa: F401
    from app.modules.items.infrastructure import tables as _i  # noqa: F401
    from app.modules.notifications.infrastructure import tables as _n  # noqa: F401
    from app.modules.reports.infrastructure import tables as _r  # noqa: F401

    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    """One transaction per request.

    Committed on success AND on PermissionDenied: the audit row for a denied
    attempt is written in the same transaction and must not be rolled back (QA2).
    Any other error rolls everything back.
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
