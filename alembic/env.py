import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context
from alembic.script import ScriptDirectory

# Append parent dir to sys.path so app modules can be imported
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.db.base import Base
import app.models  # Registers all ORM models for autogenerate detection

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
if config.config_file_name is not None:
    try:
        fileConfig(config.config_file_name)
    except Exception:
        pass

# Ensure SQLAlchemy URL in alembic points to the app setting
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

# Model metadata for 'autogenerate' support
target_metadata = Base.metadata


def process_revision_directives(context_, revision, directives) -> None:
    """Assign sequential zero-padded revision IDs (0001, 0002, ...)."""
    if not directives:
        return

    cmd_opts = getattr(config, "cmd_opts", None)
    if cmd_opts is not None and getattr(cmd_opts, "rev_id", None):
        return

    script_dir = ScriptDirectory.from_config(config)
    existing_revs = list(script_dir.walk_revisions())

    max_num = 0
    for rev in existing_revs:
        if rev.revision and rev.revision.isdigit():
            max_num = max(max_num, int(rev.revision))

    if max_num == 0 and existing_revs:
        max_num = len(existing_revs)

    directives[0].rev_id = f"{max_num + 1:04d}"


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,  # Essential for SQLite ALTER TABLE support
        process_revision_directives=process_revision_directives,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,  # Essential for SQLite ALTER TABLE support
            process_revision_directives=process_revision_directives,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
