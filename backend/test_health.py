from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import get_db
from app.main import app


def test_health_check(monkeypatch):
    engine = create_engine("sqlite://")
    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr("app.main.init_db", lambda: None)
    monkeypatch.setattr("app.main.deliver_pending", lambda: None)

    def session_dependency():
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = session_dependency
    try:
        with TestClient(app) as client:
            response = client.get("/api/v1/health")
            assert response.status_code == 200
            assert response.json()["status"] == "healthy"
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
