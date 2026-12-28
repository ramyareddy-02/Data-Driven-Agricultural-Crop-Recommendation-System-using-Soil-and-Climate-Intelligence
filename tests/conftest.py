import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from ml.predict import Recommender

RICE = {"N": 90, "P": 42, "K": 43, "temperature": 21, "humidity": 82, "ph": 6.5, "rainfall": 203}


@pytest.fixture(scope="session")
def recommender():
    return Recommender()


@pytest.fixture(scope="session")
def client():
    with TestClient(create_app()) as c:
        yield c


@pytest.fixture
def rice():
    return dict(RICE)
