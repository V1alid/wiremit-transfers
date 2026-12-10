"""API tests. They need a running Postgres loaded with db/schema.sql and db/seed.sql
(docker compose up -d db, or the CI service). They only add rows, never delete,
so they are safe to run repeatedly against the dev database."""
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app

client = TestClient(app)

# From db/seed.sql: customer 1 owns recipients 1 and 2; recipient 3 belongs to customer 2.
CUSTOMER, RECIPIENT, OTHER_RECIPIENT = 1, 1, 3


def create(amount="100.00", customer=CUSTOMER, recipient=RECIPIENT):
    return client.post("/transfers", json={"customerId": customer, "recipientId": recipient, "amount": amount})


# --- /health ---------------------------------------------------------------

def test_health_ok():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_health_reports_unreachable_db(monkeypatch):
    monkeypatch.setattr(db, "CONNINFO", "host=127.0.0.1 port=1 dbname=x user=x connect_timeout=1")
    r = client.get("/health")
    assert r.status_code == 503
    assert r.json()["status"] == "error"


# --- POST /transfers -------------------------------------------------------

def test_create_transfer_calculates_fee_and_total():
    r = create("100.00")
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "PENDING"
    assert (body["customerId"], body["recipientId"]) == (CUSTOMER, RECIPIENT)
    assert Decimal(body["amount"]) == Decimal("100.00")
    assert Decimal(body["fee"]) == Decimal("3.00")
    assert Decimal(body["total"]) == Decimal("103.00")


def test_create_transfer_applies_minimum_fee():
    body = create("10").json()
    assert Decimal(body["fee"]) == Decimal("2.00")
    assert Decimal(body["total"]) == Decimal("12.00")


@pytest.mark.parametrize("amount", ["9.99", "1000.01", "0", "-50", "10.001", "abc", None])
def test_create_transfer_rejects_bad_amount(amount):
    r = create(amount)
    assert r.status_code == 400
    assert "amount" in r.json()["detail"]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"customerId": CUSTOMER, "recipientId": RECIPIENT},
        {"customerId": "1", "recipientId": RECIPIENT, "amount": "50"},  # ids must be numbers
        {"customerId": True, "recipientId": RECIPIENT, "amount": "50"},
    ],
)
def test_create_transfer_rejects_bad_body(payload):
    assert client.post("/transfers", json=payload).status_code == 400


def test_create_transfer_unknown_customer():
    r = create(customer=999999)
    assert r.status_code == 400
    assert "Customer 999999 does not exist" in r.json()["detail"]


def test_create_transfer_recipient_of_another_customer():
    r = create(recipient=OTHER_RECIPIENT)
    assert r.status_code == 400
    assert "does not belong" in r.json()["detail"]


# --- GET /transfers/{id} ---------------------------------------------------

def test_get_transfer():
    created = create("250.00").json()
    r = client.get(f"/transfers/{created['id']}")
    assert r.status_code == 200
    assert r.json() == created


def test_get_transfer_404():
    assert client.get("/transfers/999999").status_code == 404


def test_get_transfer_id_too_large_is_400_not_500():
    assert client.get(f"/transfers/{2**63}").status_code == 400  # overflows BIGINT


# --- PATCH /transfers/{id}/cancel ------------------------------------------

def test_cancel_pending_then_conflict():
    transfer_id = create().json()["id"]

    r = client.patch(f"/transfers/{transfer_id}/cancel")
    assert r.status_code == 200
    assert r.json()["status"] == "CANCELLED"

    r = client.patch(f"/transfers/{transfer_id}/cancel")
    assert r.status_code == 409
    assert "CANCELLED" in r.json()["detail"]


def test_cancel_paid_transfer_conflicts():
    # Seed transfer 2 is PAID.
    assert client.patch("/transfers/2/cancel").status_code == 409


def test_cancel_missing_transfer():
    assert client.patch("/transfers/999999/cancel").status_code == 404


# --- GET /customers/{id}/transfers -----------------------------------------

def test_list_customer_transfers_newest_first():
    newest = create().json()
    r = client.get(f"/customers/{CUSTOMER}/transfers")
    assert r.status_code == 200
    items = r.json()
    assert items[0]["id"] == newest["id"]
    assert all(t["customerId"] == CUSTOMER for t in items)
    times = [t["createdAt"] for t in items]
    assert times == sorted(times, reverse=True)


def test_list_customer_transfers_status_filter():
    items = client.get(f"/customers/{CUSTOMER}/transfers", params={"status": "PAID"}).json()
    assert items and all(t["status"] == "PAID" for t in items)


def test_list_customer_transfers_bad_status():
    r = client.get(f"/customers/{CUSTOMER}/transfers", params={"status": "DONE"})
    assert r.status_code == 400
    assert "status" in r.json()["detail"]


def test_list_unknown_customer():
    assert client.get("/customers/999999/transfers").status_code == 404
