"""
Alembic environment — connects to the live database and runs migrations.

Reads DATABASE_URL from app.core.config.settings so the same .env / environment
variables used by the application are also used by Alembic.
"""
from __future__ import annotations

import sys
import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from alembic import context

# ── Make sure the backend package is importable ───────────────────────────────
# When Alembic is invoked from the /app working directory (as in the container)
# this is a no-op; when run from the repo root it ensures imports resolve.
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# ── Load application config + models ─────────────────────────────────────────
from app.core.config import settings          # noqa: E402
from app.core.database import Base            # noqa: E402
import app.models                             # noqa: E402, F401  — registers all ORM classes

# Alembic Config object (gives access to values in alembic.ini)
config = context.config

# Override sqlalchemy.url with the value from our app settings
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

# Interpret the config file for Python logging if present
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# MetaData for autogenerate support
target_metadata = Base.metadata


# ── Offline mode (generate SQL without a live DB connection) ──────────────────
def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


# ── Online mode (connect to DB and run migrations) ────────────────────────────
def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
