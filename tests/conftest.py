import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

from config import settings
from database import Base, get_db
from main import app

# Safety: tests only ever touch a database whose name ends in _test
TEST_DB_NAME = f"{settings.db_name}_test"
assert TEST_DB_NAME.endswith("_test")

test_engine = create_engine(
    URL.create(
        drivername="mysql+pymysql",
        username=settings.db_user,
        password=settings.db_password,
        host=settings.db_host,
        port=settings.db_port,
        database=TEST_DB_NAME,
    ),
    pool_pre_ping=True,
)
TestingSession = sessionmaker(bind=test_engine, autoflush=False)


@pytest.fixture(scope="session", autouse=True)
def create_tables():
    """Build the three tables once per test run, from the models."""
    Base.metadata.create_all(test_engine)


@pytest.fixture(autouse=True)
def clean_tables():
    """After every test, empty the tables so tests never affect each other."""
    yield
    with test_engine.begin() as conn:
        for table in ("cart", "customers", "products"):
            conn.execute(text(f"DELETE FROM {table}"))


@pytest.fixture
def client():
    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def product(client):
    r = client.post("/products", json={"name": "Test Shoes", "price": "200.00", "category": "shoes"})
    assert r.status_code == 201
    return r.json()


@pytest.fixture
def customer(client):
    r = client.post("/customers", json={"name": "Asha", "email": "asha@example.com"})
    assert r.status_code == 201
    return r.json()