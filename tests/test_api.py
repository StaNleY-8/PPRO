from datetime import timedelta
import uuid
from fastapi.testclient import TestClient
from src.main import app
from src.domain.time_utils import utc_now


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"username": "admin", "password": "qwertz78*"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_api_end_to_end_rental_flow():
    with TestClient(app) as client:
        headers = _auth_headers(client)

        # 1. Dispatch board & reports
        disp = client.get("/api/v1/equipment/dispatch-board")
        assert disp.status_code == 200
        assert disp.json()["total_items"] >= 1

        rep = client.get("/api/v1/reports/summary")
        assert rep.status_code == 200
        assert "currently_out" in rep.json()
        assert "utilization" in rep.json()

        suffix = uuid.uuid4().hex[:6].upper()
        # 2. Vytvořit unikátního zákazníka přes API
        cust_res = client.post(
            "/api/v1/customers",
            json={
                "first_name": "Lukáš",
                "last_name": "API",
                "phone": "+420 601 234 567",
                "id_card_number": f"API-OP-{suffix}",
            },
            headers=headers,
        )
        assert cust_res.status_code == 201
        customer_id = cust_res.json()["id"]

        # 3. Najít kategorii SKI a vytvořit nový volný kus vybavení pro tento test
        cats = client.get("/api/v1/categories").json()
        ski_cat = next(c for c in cats if c["code"] == "SKI")
        eq_res = client.post(
            "/api/v1/equipment",
            json={
                "category_id": ski_cat["id"],
                "inventory_number": f"API-SKI-{suffix}",
                "size_value": "175 cm",
                "manufacture_year": 2025,
                "wear_status": "NEW",
                "current_state": "AVAILABLE",
            },
            headers=headers,
        )
        assert eq_res.status_code == 201
        item_id = eq_res.json()["id"]

        # 4. Vytvořit výpůjčku přes API, vytisknout smlouvu, vrátit a ověřit zákaz smazání kusu s historií
        now = utc_now()
        rent_res = client.post(
            "/api/v1/rentals",
            json={
                "customer_id": customer_id,
                "rented_from": now.isoformat(),
                "expected_return_at": (now + timedelta(days=2)).isoformat(),
                "equipment_item_ids": [item_id],
                "deposit_amount": 500,
                "discount_amount": 50,
            },
            headers=headers,
        )
        assert rent_res.status_code == 201
        rental = rent_res.json()
        rental_id = rental["id"]
        ri_id = rental["items"][0]["id"]

        contract_res = client.get(f"/api/v1/rentals/{rental_id}/contract")
        assert contract_res.status_code == 200
        assert contract_res.json()["rental_number"] == rental["rental_number"]

        ret_res = client.post(
            f"/api/v1/rentals/{rental_id}/return",
            json={"items": [{"rental_item_id": ri_id}]},
            headers=headers,
        )
        assert ret_res.status_code == 200
        assert ret_res.json()["status"] == "RETURNED"

        # Historie výpůjček kusu se nesmí mazat
        del_res = client.delete(f"/api/v1/equipment/{item_id}", headers=headers)
        assert del_res.status_code == 400
