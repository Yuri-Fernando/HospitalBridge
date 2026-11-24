"""Run migrations on the application's configured SQLAlchemy connection."""
from alembic import context

from hospitalbridge.database import Base

connection = context.config.attributes["connection"]
context.configure(connection=connection, target_metadata=Base.metadata)
with context.begin_transaction():
    context.run_migrations()
