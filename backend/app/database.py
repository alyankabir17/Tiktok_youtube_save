import logging
import re

from sqlalchemy import event
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.config import settings

# Hosting services give postgres:// or postgresql:// links
database_url = re.sub(r"^postgres(ql)?://", "postgresql+asyncpg://", settings.DATABASE_URL.strip())

# asyncpg waits 60 seconds by default, which looks like the app has frozen
connect_args: dict = {"timeout": 8}


def needs_encryption(url: str) -> bool:
    """Everything that crosses the internet. Not this computer, or a Docker service like "postgres"."""
    address = make_url(url)
    return "." in (address.host or "") and address.host != "127.0.0.1" and "ssl" not in address.query


if needs_encryption(database_url):
    connect_args["ssl"] = "require"

engine = create_async_engine(
    database_url,
    echo=False,
    connect_args=connect_args,
    poolclass=NullPool,
)

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class DatabaseUnavailable(Exception):
    """No connection to the database. The message is shown to the person using the app."""


@event.listens_for(engine.sync_engine, "do_connect")
def _connect(dialect, _record, args, kwargs):
    try:
        return dialect.connect(*args, **kwargs)
    except OSError as exc:  # includes timeouts and unknown hosts
        raise DatabaseUnavailable(
            "The database can't be reached. Your network may be blocking it. Turn on your VPN and try again."
        ) from exc
    except Exception as exc:
        logging.getLogger(__name__).warning("The database refused the connection: %s", type(exc).__name__)
        raise DatabaseUnavailable(
            "The database refused the connection. Check DATABASE_URL in backend/.env."
        ) from exc


class Base(DeclarativeBase):
    pass


async def init_db():
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    except Exception as e:
        logging.getLogger(__name__).warning(f"Auto database table initialization skipped/failed: {e}")


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
