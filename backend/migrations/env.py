import asyncio
from logging.config import fileConfig
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

from app.core.config import settings
import app.models
from app.models.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
current_url = config.get_main_option("sqlalchemy.url")
if not current_url or "postgresql+asyncpg://think2act:think2act_password@localhost:5432" in current_url:
    config.set_main_option("sqlalchemy.url", settings.DATABASE_URL.replace("%", "%%"))

def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()

def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()

async def run_async_migrations() -> None:
    cfg_section = dict(config.get_section(config.config_ini_section, {}))
    cfg_section["sqlalchemy.url"] = config.get_main_option("sqlalchemy.url")
    if settings.ENVIRONMENT == "production" and cfg_section["sqlalchemy.url"].startswith("postgresql+asyncpg://"):
        from sqlalchemy.engine import make_url
        url = make_url(cfg_section["sqlalchemy.url"]).difference_update_query(["sslmode", "channel_binding"])
        cfg_section["sqlalchemy.url"] = url.render_as_string(hide_password=False)
        import ssl
        import certifi
        cfg_section["sqlalchemy.connect_args"] = {"ssl": ssl.create_default_context(cafile=certifi.where())}
    connectable = async_engine_from_config(
        cfg_section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()

def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        do_run_migrations(connection)
    else:
        asyncio.run(run_async_migrations())

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
