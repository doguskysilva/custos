import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from src.components.settings import Settings
from src.dependencies import get_database, get_fraud_client, get_settings
from src.main import app
from tests.fakes import fraud_client_for, unreachable


@pytest.fixture()
def get_settings_override():
    return Settings(database_url="sqlite://")


@pytest.fixture()
def get_database_override(get_settings_override: Settings):
    engine = create_engine(
        get_settings_override.database_url,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    SQLModel.metadata.drop_all(bind=engine)
    SQLModel.metadata.create_all(bind=engine)

    try:
        db = Session(engine, autoflush=False)
        yield db
    finally:
        db.close()


@pytest.fixture
def client(get_settings_override, get_database_override):
    # override dependencues
    app.dependency_overrides[get_settings] = lambda: get_settings_override
    app.dependency_overrides[get_database] = lambda: get_database_override
    app.dependency_overrides[get_fraud_client] = lambda: fraud_client_for(unreachable)

    return TestClient(app)
