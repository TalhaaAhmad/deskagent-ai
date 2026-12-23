"""Alembic runs this file for every command."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.config import settings
from app.db.models import Base

config = context.config
if config.config_file_name and config.attributes.get("log", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# The tests set "url" to use their own database.
url = config.attributes.get("url", settings.database_url)

if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, poolclass=pool.NullPool, connect_args={"connect_timeout": 10})
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
