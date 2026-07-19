"""Database engine, session factory, and base model."""
import logging

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import settings

logger = logging.getLogger("finance_copilot.db")

engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# SQLAlchemy type -> SQL DDL for the additive migration below. Kept deliberately
# small: this handles new nullable columns, which is the only schema change we
# make after a release.
_DDL_TYPES = {
    "TEXT": "TEXT",
    "VARCHAR": "VARCHAR",
    "INTEGER": "INTEGER",
    "BOOLEAN": "BOOLEAN",
    "DATETIME": "TIMESTAMP",
    "TIMESTAMP": "TIMESTAMP",
}


def _ensure_columns() -> None:
    """Add nullable columns that exist on the models but not yet in the table.

    create_all never alters an existing table, so a running deployment with a
    persistent volume would keep an old schema and fail at query time. Rather
    than force a destructive volume reset, we additively patch missing nullable
    columns. Anything more involved than this should use a real migration tool.
    """
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table_name, table in Base.metadata.tables.items():
            if table_name not in existing_tables:
                continue
            present = {c["name"] for c in inspector.get_columns(table_name)}
            for column in table.columns:
                if column.name in present or not column.nullable:
                    continue
                type_name = type(column.type).__name__.upper()
                ddl_type = _DDL_TYPES.get(type_name)
                if not ddl_type:
                    logger.warning(
                        "Skipping auto add of %s.%s (unmapped type %s)",
                        table_name, column.name, type_name,
                    )
                    continue
                conn.execute(
                    text(f'ALTER TABLE "{table_name}" ADD COLUMN "{column.name}" {ddl_type}')
                )
                logger.info("Added missing column %s.%s", table_name, column.name)


def init_db():
    """Create tables, then additively patch any newly added nullable columns."""
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    try:
        _ensure_columns()
    except Exception as exc:  # noqa: BLE001
        logger.error("Column check failed (continuing): %s", exc)
