"""Configure migrations with the same connection settings as the application."""
from alembic import context

from app.database import Base, engine
from app import models  # register mapped tables with Base.metadata


def migrate():
    options = dict(target_metadata=Base.metadata, compare_server_default=True)
    if context.is_offline_mode():
        context.configure(url=engine.url, literal_binds=True, **options)
        with context.begin_transaction():
            context.run_migrations()
    else:
        with engine.connect() as connection:
            context.configure(connection=connection, **options)
            with context.begin_transaction():
                context.run_migrations()


migrate()
