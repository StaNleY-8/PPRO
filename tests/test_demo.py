import pytest
from fastapi.testclient import TestClient
from src.main import app

client = TestClient(app)


def test_health_check():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


def test_login_success():
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "qwertz78*"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["username"] == "admin"


def test_login_invalid_password():
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "wrongpassword"},
    )
    assert response.status_code == 401


def test_auth_me_with_token():
    # 1. Login
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "qwertz78*"},
    )
    token = login_res.json()["access_token"]

    # 2. Get profile
    headers = {"Authorization": f"Bearer {token}"}
    profile_res = client.get("/api/v1/auth/me", headers=headers)
    assert profile_res.status_code == 200
    profile = profile_res.json()
    assert profile["username"] == "admin"
    assert profile["role"] == "admin"


def test_equipment_crud_cycle():
    # 1. Login to get token
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "qwertz78*"},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Get existing categories
    cat_res = client.get("/api/v1/categories")
    assert cat_res.status_code == 200
    categories = cat_res.json()
    assert len(categories) > 0
    cat_id = categories[0]["id"]

    # 3. Create new equipment item
    new_item_data = {
        "inventory_number": "TEST-SKI-999",
        "category_id": cat_id,
        "size_value": "175 cm",
        "manufacture_year": 2024,
        "wear_status": "NEW",
        "current_state": "AVAILABLE",
        "notes": "Testovací lyže pro automatizovaný test",
    }
    create_res = client.post("/api/v1/equipment", json=new_item_data, headers=headers)
    assert create_res.status_code == 201
    created_item = create_res.json()
    item_id = created_item["id"]
    assert created_item["inventory_number"] == "TEST-SKI-999"

    # 4. Duplicate inventory number should fail (business rule)
    dup_res = client.post("/api/v1/equipment", json=new_item_data, headers=headers)
    assert dup_res.status_code == 400

    # 5. Read created item
    get_res = client.get(f"/api/v1/equipment/{item_id}")
    assert get_res.status_code == 200
    assert get_res.json()["inventory_number"] == "TEST-SKI-999"

    # 6. Update item (e.g. state change to IN_SERVICE)
    update_data = {
        "current_state": "IN_SERVICE",
        "notes": "Přesunuto do servisu",
    }
    update_res = client.put(f"/api/v1/equipment/{item_id}", json=update_data, headers=headers)
    assert update_res.status_code == 200
    assert update_res.json()["current_state"] == "IN_SERVICE"

    # 7. Delete item
    del_res = client.delete(f"/api/v1/equipment/{item_id}", headers=headers)
    assert del_res.status_code == 204

    # 8. Verify deleted item is not found
    after_del_res = client.get(f"/api/v1/equipment/{item_id}")
    assert after_del_res.status_code == 404
