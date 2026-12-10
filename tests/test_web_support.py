"""Endpoints the web page uses, and the page itself being served."""

import pytest


def test_list_customers_alphabetical(client):
    response = client.get("/customers")

    assert response.status_code == 200
    names = [c["fullName"] for c in response.json()]
    assert names == ["Nyasha Mutasa", "Rudo Chikomo", "Tatenda Mapfumo", "Tendai Moyo"]


def test_list_recipients_of_customer(client):
    response = client.get("/customers/1/recipients")

    assert response.status_code == 200
    assert [r["fullName"] for r in response.json()] == ["Chipo Moyo", "Farai Moyo"]
    assert all(r["customerId"] == 1 for r in response.json())


def test_list_recipients_unknown_customer(client):
    assert client.get("/customers/999/recipients").status_code == 404


@pytest.mark.parametrize(
    ("amount", "fee", "total"),
    [("10", "2.00", "12.00"), ("66.67", "2.00", "68.67"), ("1000", "30.00", "1030.00")],
)
def test_fee_quote(client, amount, fee, total):
    response = client.get("/fees", params={"amount": amount})

    assert response.status_code == 200
    assert response.json() == {"amount": f"{float(amount):.2f}", "fee": fee, "total": total, "currency": "USD"}


@pytest.mark.parametrize("amount", ["9.99", "1000.01", "10.001", "abc"])
def test_fee_quote_rejects_invalid_amount(client, amount):
    assert client.get("/fees", params={"amount": amount}).status_code == 400


def test_fee_quote_saves_nothing(client):
    before = client.get("/customers/1/transfers").json()

    client.get("/fees", params={"amount": "100"})

    assert client.get("/customers/1/transfers").json() == before


def test_web_page_is_served(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "WIREMIT GT Dev Stephen" in response.text
    assert client.get("/app.js").status_code == 200
    assert client.get("/style.css").status_code == 200


def test_api_routes_still_win_over_the_page(client):
    # The page is mounted at "/", but API paths must still reach the API.
    assert client.get("/health").json() == {"status": "ok"}
