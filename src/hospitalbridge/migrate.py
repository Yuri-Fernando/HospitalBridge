"""Apply and verify the packaged Alembic revisions."""
import argparse
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.engine import Engine

from .database import make_engine


def migration_config() -> Config:
    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).with_name("migrations")).replace("%", "%%")
    )
    return config


def upgrade_database(engine: Engine) -> None:
    config = migration_config()
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


def require_current_schema(engine: Engine) -> None:
    expected = set(ScriptDirectory.from_config(migration_config()).get_heads())
    with engine.connect() as connection:
        actual = set(MigrationContext.configure(connection).get_current_heads())
    if actual != expected:
        raise RuntimeError("Database schema is out of date. Run python -m hospitalbridge.migrate.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check without applying migrations")
    args = parser.parse_args()
    engine = make_engine()
    try:
        if not args.check:
            upgrade_database(engine)
        require_current_schema(engine)
    finally:
        engine.dispose()
    print("HospitalBridge database schema is current.")


if __name__ == "__main__":
    main()
