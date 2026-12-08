"""Alembic entry point: runs migrations against the database from db.get_engine().

No credentials here or in alembic.ini: POSTGRES_* come from the environment, the same
settings the API uses. Set POSTGRES_DB to target another database, for example a scratch one.
"""

from logging.config import fileConfig

from alembic import context

from db import get_engine

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name)

# shortcut: online mode only (no --sql); add offline mode if SQL scripts are needed.
if context.is_offline_mode():
    raise SystemExit("Offline mode is not supported: run against a database.")

with get_engine().connect() as connection:
    # Migrations are written by hand with op.* calls, so there is no metadata to compare.
    context.configure(connection=connection, target_metadata=None)
    with context.begin_transaction():
        context.run_migrations()
