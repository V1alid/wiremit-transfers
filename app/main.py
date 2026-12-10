from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Optional

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Path
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import db
from app.fees import calculate_fee

Status = Literal["PENDING", "PAID", "FAILED", "CANCELLED"]
MAX_ID = 2**63 - 1  # Postgres BIGINT; larger ids would crash the query instead of returning 404


class TransferIn(BaseModel):
    customerId: int = Field(gt=0, le=MAX_ID, strict=True)
    recipientId: int = Field(gt=0, le=MAX_ID, strict=True)
    amount: Decimal = Field(ge=10, le=1000, decimal_places=2)


class TransferOut(BaseModel):
    id: int
    customerId: int
    recipientId: int
    amount: Decimal  # serialised as a string, e.g. "100.00", so no float rounding in JSON
    fee: Decimal
    total: Decimal
    status: Status
    createdAt: datetime


COLUMNS = """id, customer_id AS "customerId", recipient_id AS "recipientId",
             amount, fee, total, status, created_at AS "createdAt"
"""

Id = Annotated[int, Path(gt=0, le=MAX_ID)]

app = FastAPI(title="Wiremit Transfers")


@app.exception_handler(RequestValidationError)
async def bad_request(_, exc: RequestValidationError):
    # FastAPI's default is 422; the brief asks for 400 with a clear message.
    msgs = [f"{'.'.join(str(p) for p in e['loc'][1:]) or 'body'}: {e['msg']}" for e in exc.errors()]
    return JSONResponse(status_code=400, content={"detail": "; ".join(msgs)})


@app.exception_handler(psycopg.OperationalError)
async def db_unavailable(_, exc):
    return JSONResponse(status_code=503, content={"detail": "Database unavailable"})


@app.get("/health")
def health():
    try:
        with db.connect() as conn:
            conn.execute("SELECT 1")
    except psycopg.Error:
        return JSONResponse(status_code=503, content={"status": "error", "detail": "Database unreachable"})
    return {"status": "ok"}


@app.post("/transfers", status_code=201, response_model=TransferOut)
def create_transfer(body: TransferIn, conn=Depends(db.get_conn)):
    if not conn.execute("SELECT 1 FROM customers WHERE id = %s", (body.customerId,)).fetchone():
        raise HTTPException(400, f"Customer {body.customerId} does not exist")
    if not conn.execute(
        "SELECT 1 FROM recipients WHERE id = %s AND customer_id = %s",
        (body.recipientId, body.customerId),
    ).fetchone():
        raise HTTPException(400, f"Recipient {body.recipientId} does not belong to customer {body.customerId}")

    fee = calculate_fee(body.amount)
    return conn.execute(
        f"""INSERT INTO transfers (customer_id, recipient_id, amount, fee, total)
            VALUES (%s, %s, %s, %s, %s) RETURNING {COLUMNS}""",
        (body.customerId, body.recipientId, body.amount, fee, body.amount + fee),
    ).fetchone()


@app.get("/transfers/{transfer_id}", response_model=TransferOut)
def get_transfer(transfer_id: Id, conn=Depends(db.get_conn)):
    row = conn.execute(f"SELECT {COLUMNS} FROM transfers WHERE id = %s", (transfer_id,)).fetchone()
    if not row:
        raise HTTPException(404, f"Transfer {transfer_id} not found")
    return row


@app.patch("/transfers/{transfer_id}/cancel", response_model=TransferOut)
def cancel_transfer(transfer_id: Id, conn=Depends(db.get_conn)):
    # One conditional UPDATE: two cancels (or a cancel racing a payout) can't both win.
    row = conn.execute(
        f"""UPDATE transfers SET status = 'CANCELLED'
            WHERE id = %s AND status = 'PENDING' RETURNING {COLUMNS}""",
        (transfer_id,),
    ).fetchone()
    if row:
        return row
    current = conn.execute("SELECT status FROM transfers WHERE id = %s", (transfer_id,)).fetchone()
    if not current:
        raise HTTPException(404, f"Transfer {transfer_id} not found")
    raise HTTPException(409, f"Transfer {transfer_id} is {current['status']}; only PENDING transfers can be cancelled")


@app.get("/customers/{customer_id}/transfers", response_model=list[TransferOut])
def list_customer_transfers(customer_id: Id, status: Optional[Status] = None, conn=Depends(db.get_conn)):
    if not conn.execute("SELECT 1 FROM customers WHERE id = %s", (customer_id,)).fetchone():
        raise HTTPException(404, f"Customer {customer_id} not found")
    return conn.execute(
        f"""SELECT {COLUMNS} FROM transfers
            WHERE customer_id = %s AND (%s::text IS NULL OR status = %s)
            ORDER BY created_at DESC, id DESC""",
        (customer_id, status, status),
    ).fetchall()
