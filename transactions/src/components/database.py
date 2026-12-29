from typing import Callable

from sqlmodel import Session, create_engine

from src.components.settings import Settings


def get_db_session(settings: Settings) -> Callable[[], Session]:
    engine = create_engine(
        settings.database_url, connect_args={"check_same_thread": False}
    )

    def session_factory() -> Session:
        return Session(engine, autoflush=False)

    return session_factory
