"""API tests for the transfer endpoints.

They run against the sample data in db/seed.sql:
  customer 1 Tendai Moyo     -> recipients 1, 2; transfers 1-4 (3 is PENDING)
  customer 2 Rudo Chikomo    -> recipient 3;     transfers 5-8
  customer 3 Tatenda Mapfumo -> recipient 4;     transfers 9-12
  customer 4 Nyasha Mutasa   -> recipient 5;     no transfers
"""

import pytest

VALID_BODY = {"customerId": 1, "recipientId": 1, "amount": 100}


# ----------------------------------------------------------------------
# POST /transfers
# ----------------------------------------------------------------------


def test_create_transfer_returns_201_with_fee_and_total(client):
    response = client.post("/transfers", json=VALID_BODY)

    assert response.status_code == 201
    body = response.json()
    assert body["customerId"] == 1
    assert body["recipientId"] == 1
    assert body["amount"] == "100.00"
    assert body["fee"] == "3.00"
    assert body["total"] == "103.00"
    assert body["status"] == "PENDING"
    assert body["currency"] == "USD"


def test_create_transfer_is_saved(client):
    created = client.post("/transfers", json=VALID_BODY).json()

    fetched = client.get(f"/transfers/{created['id']}")

    assert fetched.status_code == 200
    assert fetched.json() == created


@pytest.mark.parametrize(
    ("amount", "fee", "total"),
    [
        (10, "2.00", "12.00"),  # lowest allowed amount, minimum fee
        ("66.67", "2.00", "68.67"),  # amount sent as a string also works
        (66.84, "2.01", "68.85"),  # JSON decimal number stays exact
        (1000, "30.00", "1030.00"),  # highest allowed amount
    ],
)
def test_create_transfer_fee_examples(client, amount, fee, total):
    response = client.post("/transfers", json={**VALID_BODY, "amount": amount})

    assert response.status_code == 201
    assert response.json()["fee"] == fee
    assert response.json()["total"] == total


@pytest.mark.parametrize(
    ("changes", "field", "message_part"),
    [
        ({"amount": 9.99}, "amount", "between 10.00 and 1000.00"),
        ({"amount": 1000.01}, "amount", "between 10.00 and 1000.00"),
        ({"amount": 0}, "amount", "between 10.00 and 1000.00"),
        ({"amount": -50}, "amount", "between 10.00 and 1000.00"),
        ({"amount": 10.001}, "amount", "2 decimal places"),
        ({"amount": "ten"}, "amount", "valid decimal"),
        ({"amount": None}, "amount", "Decimal input"),
        ({"customerId": "1"}, "customerId", "valid integer"),
        ({"customerId": 0}, "customerId", "greater than 0"),
        ({"recipientId": 1.5}, "recipientId", "valid integer"),
        ({"ammount": 100}, "ammount", "Extra inputs"),  # typo is rejected
    ],
)
def test_create_transfer_rejects_invalid_input(client, changes, field, message_part):
    response = client.post("/transfers", json={**VALID_BODY, **changes})

    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "Invalid request"
    matching = [d for d in body["details"] if d["field"] == field]
    assert matching, body
    assert message_part in matching[0]["message"]


def test_create_transfer_missing_fields(client):
    response = client.post("/transfers", json={})

    assert response.status_code == 400
    fields = {d["field"] for d in response.json()["details"]}
    assert fields == {"customerId", "recipientId", "amount"}


def test_create_transfer_rejects_malformed_json(client):
    response = client.post(
        "/transfers", content="not json", headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 400


def test_create_transfer_unknown_customer(client):
    response = client.post("/transfers", json={**VALID_BODY, "customerId": 999})

    assert response.status_code == 400
    assert response.json() == {"error": "Customer 999 does not exist"}


def test_create_transfer_unknown_recipient(client):
    response = client.post("/transfers", json={**VALID_BODY, "recipientId": 999})

    assert response.status_code == 400
    assert response.json() == {"error": "Recipient 999 does not exist"}


def test_create_transfer_recipient_of_another_customer(client):
    # Recipient 3 belongs to customer 2, not customer 1.
    response = client.post("/transfers", json={**VALID_BODY, "recipientId": 3})

    assert response.status_code == 400
    assert response.json() == {"error": "Recipient 3 does not belong to customer 1"}


def test_invalid_transfer_is_not_saved(client):
    before = len(client.get("/customers/1/transfers").json())

    client.post("/transfers", json={**VALID_BODY, "recipientId": 3})

    after = len(client.get("/customers/1/transfers").json())
    assert after == before


# ----------------------------------------------------------------------
# GET /transfers/{id}
# ----------------------------------------------------------------------


def test_get_transfer(client):
    response = client.get("/transfers/1")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == 1
    assert body["amount"] == "100.00"
    assert body["status"] == "PAID"


def test_get_transfer_not_found(client):
    response = client.get("/transfers/999")

    assert response.status_code == 404
    assert response.json() == {"error": "Transfer 999 not found"}


def test_get_transfer_invalid_id(client):
    assert client.get("/transfers/abc").status_code == 400


# ----------------------------------------------------------------------
# PATCH /transfers/{id}/cancel
# ----------------------------------------------------------------------


def test_cancel_pending_transfer(client):
    response = client.patch("/transfers/3/cancel")  # transfer 3 is PENDING

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"
    assert client.get("/transfers/3").json()["status"] == "CANCELLED"


@pytest.mark.parametrize(
    ("transfer_id", "status"),
    [(1, "PAID"), (6, "FAILED"), (7, "CANCELLED")],
)
def test_cancel_non_pending_transfer_returns_409(client, transfer_id, status):
    response = client.patch(f"/transfers/{transfer_id}/cancel")

    assert response.status_code == 409
    assert status in response.json()["error"]
    # ...and the transfer is left unchanged.
    assert client.get(f"/transfers/{transfer_id}").json()["status"] == status


def test_cancel_twice_returns_409_the_second_time(client):
    assert client.patch("/transfers/3/cancel").status_code == 200
    assert client.patch("/transfers/3/cancel").status_code == 409


def test_cancel_missing_transfer_returns_404(client):
    assert client.patch("/transfers/999/cancel").status_code == 404


# ----------------------------------------------------------------------
# GET /customers/{id}/transfers
# ----------------------------------------------------------------------


def test_list_customer_transfers_newest_first(client):
    response = client.get("/customers/1/transfers")

    assert response.status_code == 200
    transfers = response.json()
    assert [t["id"] for t in transfers] == [3, 2, 1, 4]
    assert all(t["customerId"] == 1 for t in transfers)
    created = [t["createdAt"] for t in transfers]
    assert created == sorted(created, reverse=True)


def test_list_customer_transfers_status_filter(client):
    response = client.get("/customers/2/transfers", params={"status": "PENDING"})

    assert response.status_code == 200
    assert [t["id"] for t in response.json()] == [5]


def test_list_customer_transfers_includes_new_transfer_first(client):
    created = client.post("/transfers", json=VALID_BODY).json()

    transfers = client.get("/customers/1/transfers").json()

    assert transfers[0]["id"] == created["id"]


def test_list_customer_with_no_transfers(client):
    response = client.get("/customers/4/transfers")

    assert response.status_code == 200
    assert response.json() == []


def test_list_customer_transfers_invalid_status(client):
    response = client.get("/customers/1/transfers", params={"status": "DONE"})

    assert response.status_code == 400
    assert response.json()["details"][0]["field"] == "status"


def test_list_unknown_customer_returns_404(client):
    response = client.get("/customers/999/transfers")

    assert response.status_code == 404
