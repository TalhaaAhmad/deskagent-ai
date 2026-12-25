def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_services_match_the_contract(client):
    body = client.get("/api/owner/services").json()
    assert body["total"] == 10
    service = body["items"][0]
    assert service.pop("updated_at").endswith("+05:00")
    assert service == {
        "id": 1,
        "name": "AC service",
        "other_names": ["AC ki safai", "AC wash"],
        "skill": "ac",
        "duration_min": 90,
        "price": 2500,
        "visit_fee": 500,
        "active": True,
    }


def test_products_can_be_paged(client):
    body = client.get("/api/owner/products?limit=1&offset=1").json()
    assert body["total"] == 20
    assert [item["name"] for item in body["items"]] == ["AC filter"]


def test_wrong_input_uses_our_error_format(client):
    response = client.get("/api/owner/services?limit=500")
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "invalid_input"
    assert "limit" in error["fields"]


def test_unknown_address_uses_our_error_format(client):
    response = client.get("/api/nothing-here")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Not found.", "fields": {}}}
