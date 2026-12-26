import asyncio
from logging.config import fileConfig

import app.models  # noqa: F401  registers every table
from alembic import context
from app.database import Base, database_url, engine

fileConfig(context.config.config_file_name)


def run_migrations(connection=None) -> None:
    if connection is None:  # "alembic upgrade --sql" only prints the statements
        context.configure(url=database_url, target_metadata=Base.metadata, literal_binds=True)
    else:
        context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_on_database() -> None:
    async with engine.connect() as connection:
        await connection.run_sync(run_migrations)


if context.is_offline_mode():
    run_migrations()
else:
    asyncio.run(run_on_database())
