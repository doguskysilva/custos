from pathlib import Path
from typing import Callable

from sqlalchemy import make_url
from sqlmodel import Session, SQLModel, create_engine

from src.components.settings import Settings


def get_db_session(settings: Settings) -> Callable[[], Session]:
    engine = create_engine(
        settings.database_url, connect_args={"check_same_thread": False}
    )

    def session_factory() -> Session:
        return Session(engine, autoflush=False)

    return session_factory


def init_database(settings: Settings) -> None:
    """Create the SQLite folder and any missing tables."""
    database = make_url(settings.database_url).database
    if database and database != ":memory:":
        Path(database).parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(settings.database_url)
    SQLModel.metadata.create_all(engine)
    engine.dispose()
