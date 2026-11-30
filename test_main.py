from fastapi.testclient import TestClient

from main import app, items_db

client = TestClient(app)


def setup_function():
    items_db.clear()


def test_read_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to the FastAPI server"}


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_get_item():
    payload = {"name": "Widget", "description": "A simple widget", "price": 9.99}
    create_response = client.post("/items", json=payload)
    assert create_response.status_code == 201
    created = create_response.json()
    assert created["name"] == "Widget"
    assert created["price"] == 9.99
    item_id = created["id"]

    get_response = client.get(f"/items/{item_id}")
    assert get_response.status_code == 200
    assert get_response.json() == created

    list_response = client.get("/items")
    assert list_response.status_code == 200
    assert list_response.json() == [created]


def test_get_missing_item():
    response = client.get("/items/999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Item not found"}
