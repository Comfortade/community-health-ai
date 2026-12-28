"""Alembic environment bound to application settings and model metadata."""

from logging.config import fileConfig

import app.models  # noqa: F401 - register all mapped classes on Base.metadata
from app.core.config import get_settings
from app.db.session import Base
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from alembic import context

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
_EXTERNAL_INFRASTRUCTURE_TABLES = {
    "geography_columns",
    "geometry_columns",
    "raster_columns",
    "raster_overviews",
    "spatial_ref_sys",
}
_LANGGRAPH_TABLES = {
    "checkpoint_blobs",
    "checkpoint_migrations",
    "checkpoint_writes",
    "checkpoints",
}


def include_object(object_, name, type_, reflected, compare_to) -> bool:
    """Keep PostGIS extension-owned catalog tables out of app schema drift."""
    if type_ == "table" and reflected and name in (
        _EXTERNAL_INFRASTRUCTURE_TABLES | _LANGGRAPH_TABLES
    ):
        return False
    return True


def run_migrations_offline() -> None:
    """Render migrations without opening a database connection."""
    context.configure(
        url=get_settings().database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against the configured PostgreSQL or test SQLite database."""
    settings = get_settings()
    connectable = create_engine(settings.database_url, poolclass=NullPool)
    try:
        with connectable.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                include_object=include_object,
                render_as_batch=settings.database_url.startswith("sqlite"),
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
