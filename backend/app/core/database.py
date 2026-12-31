from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker
)

from sqlalchemy.pool import NullPool
from sqlalchemy.orm import declarative_base
from sqlalchemy.engine import make_url

from app.core.config import settings


# Get database URL from environment
database_url = settings.DATABASE_URL

# Extra connection settings
connect_args = {}

# Configure PostgreSQL + asyncpg
if database_url.startswith("postgresql+asyncpg://"):

    url = make_url(database_url)

    # Remove parameters that asyncpg does not accept
    url = url.difference_update_query(
        ["sslmode", "channel_binding"]
    )

    database_url = url

    # The local Compose service uses a private network without TLS.
    if url.host != "postgres" or settings.ENVIRONMENT != "development":
        if settings.ENVIRONMENT == "production":
            import ssl
            import certifi

            connect_args = {"ssl": ssl.create_default_context(cafile=certifi.where())}
        else:
            connect_args = {"ssl": "require"}


# Create database engine
engine = create_async_engine(
    database_url,
    echo=False,
    future=True,
    **({"poolclass": NullPool} if settings.VERCEL_ENV else {}),
    connect_args=connect_args
)


# Create database sessions
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)


# Base class for database models
Base = declarative_base()


# Database dependency
async def get_db():

    async with AsyncSessionLocal() as session:

        try:
            yield session

        finally:
            await session.close()