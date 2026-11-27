from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import main
from app.database import Base, get_db


def test_menu_order_and_status_lifecycle(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(main, "engine", engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(main.app) as client:
            assert client.get("/api/health").json() == {
                "status": "ok",
                "database": "connected",
            }
            redirect = client.get("/", follow_redirects=False)
            assert redirect.status_code == 307
            page = client.get(redirect.headers["location"])
            assert "EstuLanches" in page.text
            assert 'href="style.css"' in page.text
            assert client.get("/static/style.css").status_code == 200
            preflight = client.options(
                "/api/menu",
                headers={
                    "Origin": "http://127.0.0.1:5500",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "content-type",
                },
            )
            assert preflight.headers["access-control-allow-origin"] == "http://127.0.0.1:5500"

            created = client.post("/api/menu", json={
                "name": "Pão de queijo",
                "description": "Assado na hora",
                "price": "3.50",
            })
            assert created.status_code == 201
            item_id = created.json()["id"]
            assert client.post("/api/menu", json={
                "name": "Pão de queijo",
                "price": "3.50",
            }).status_code == 409

            order = client.post("/api/orders", json={
                "items": [
                    {"menu_item_id": item_id, "quantity": 2},
                    {"menu_item_id": item_id, "quantity": 1},
                ],
            })
            assert order.status_code == 201
            assert order.json()["total"] == "10.50"
            assert order.json()["items"][0]["quantity"] == 3

            updated = client.patch(
                f"/api/orders/{order.json()['id']}/status?new_status=ready"
            )
            assert updated.status_code == 200
            assert updated.json()["status"] == "ready"

            assert client.patch(
                f"/api/menu/{item_id}", json={"available": False}
            ).status_code == 200
            unavailable_order = client.post("/api/orders", json={
                "items": [{"menu_item_id": item_id, "quantity": 1}],
            })
            assert unavailable_order.status_code == 409
    finally:
        main.app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
