from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from app.shared.config import get_settings
from app.shared.db import Base, load_models

if context.config.config_file_name:
    fileConfig(context.config.config_file_name)

load_models()
url = context.config.get_main_option("sqlalchemy.url") or get_settings().database_url


def run_offline() -> None:
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_online() -> None:
    engine = create_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_offline()
else:
    run_online()
