from logging.config import fileConfig

from alembic import context

from vizflow.database_settings import primary_database_url
from vizflow.db import Base
from vizflow import models  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", primary_database_url().replace('%', '%%'))
if config.config_file_name: fileConfig(config.config_file_name)
target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(url=config.get_main_option("sqlalchemy.url"), target_metadata=target_metadata, literal_binds=True, render_as_batch=True)
    with context.begin_transaction(): context.run_migrations()


def run_migrations_online():
    from vizflow.db import engine
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
        with context.begin_transaction(): context.run_migrations()


run_migrations_offline() if context.is_offline_mode() else run_migrations_online()
