payload = {
    "order_number": "ORD-123",
    "return_amount": 1000.0,
    "reason": "defect",
    "documents_complete": True,
    "customer_name": "Ivan",
}


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": "ok"}


def test_create_request(client):
    r = client.post("/api/v1/return-requests", json=payload)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "created"
    assert body["number"].startswith("RET-")
    assert body["customer_name"] == "Ivan"


def test_perform_action_approve(client):
    r = client.post("/api/v1/return-requests", json=payload)
    rid = r.json()["id"]
    client.post(
        f"/api/v1/return-requests/{rid}/actions/submit",
        headers={"X-Role": "customer", "X-Actor": "Ivan"},
    )
    r2 = client.post(
        f"/api/v1/return-requests/{rid}/actions/approve",
        headers={"X-Role": "operator", "X-Actor": "Petr"},
    )
    assert r2.status_code == 200
    assert r2.json()["status"] == "approved"


def test_forbidden_action(client):
    r = client.post("/api/v1/return-requests", json=payload)
    rid = r.json()["id"]
    # Переводим заявку в статус on_review
    client.post(
        f"/api/v1/return-requests/{rid}/actions/submit",
        headers={"X-Role": "customer", "X-Actor": "Ivan"},
    )
    r2 = client.post(
        f"/api/v1/return-requests/{rid}/actions/approve",
        headers={"X-Role": "customer", "X-Actor": "Ivan"},
    )
    assert r2.status_code == 403
    assert r2.json()["error"] == "FORBIDDEN"


def test_conflict_action(client):
    r = client.post("/api/v1/return-requests", json=payload)
    rid = r.json()["id"]
    r2 = client.post(
        f"/api/v1/return-requests/{rid}/actions/approve",
        headers={"X-Role": "operator", "X-Actor": "Petr"},
    )
    assert r2.status_code == 409
    assert r2.json()["error"] == "INVALID_STATE"


def test_parallel_completion(client):
    r = client.post("/api/v1/return-requests", json=payload)
    rid = r.json()["id"]
    client.post(
        f"/api/v1/return-requests/{rid}/actions/submit",
        headers={"X-Role": "customer", "X-Actor": "Ivan"},
    )
    client.post(
        f"/api/v1/return-requests/{rid}/actions/approve",
        headers={"X-Role": "operator", "X-Actor": "Petr"},
    )
    r = client.post(
        f"/api/v1/return-requests/{rid}/actions/receive_goods",
        headers={"X-Role": "warehouse", "X-Actor": "Worker"},
    )
    assert r.json()["status"] == "warehouse_done"
    r = client.post(
        f"/api/v1/return-requests/{rid}/actions/refund",
        headers={"X-Role": "accounting", "X-Actor": "Accountant"},
    )
    assert r.json()["status"] == "completed"