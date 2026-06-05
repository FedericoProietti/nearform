import pytest
from unittest.mock import MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import redis

import bookstore_mysql_app.app.main as app_main
from app.database import Base, get_db
from app.cache import get_redis_client
from app.events import publisher
from app.main import app

# Use in-memory SQLite for testing
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="session", autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def db():
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()

@pytest.fixture
def mock_redis():
    mock = MagicMock()
    # Mock some common methods
    mock.get.return_value = None
    mock.scan_iter.return_value = []
    mock.zrevrange.return_value = []
    return mock

@pytest.fixture
def mock_kafka():
    # Mock the publisher in app.events
    original_enabled = publisher.enabled
    publisher.enabled = False
    publisher._producer = MagicMock()
    yield publisher._producer
    publisher.enabled = original_enabled
    publisher._producer = None

@pytest.fixture
def client(db, mock_redis):
    def override_get_db():
        try:
            yield db
        finally:
            pass

    def override_get_redis_client():
        return mock_redis

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis_client] = override_get_redis_client
    app_main.engine = engine

    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        yield c
    
    app.dependency_overrides.clear()
