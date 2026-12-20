"""
ILLAM Backend - Material Quotation, Orders & Delivery Tracking
backend/app/platform/orders.py
"""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.auth.deps import CurrentUser, get_current_user
from app.db import create_notification, get_conn, log_audit, utc_now_iso
from app.resources.repository import NotFoundError as ResourceNotFoundError
from app.resources.routers import _repo as _resource_repo

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])

VALID_ORDER_STATUS_TRANSITIONS = {
    "Quotation Requested": {"Quoted", "Ordered", "Cancelled"},
    "Quoted": {"Ordered", "Cancelled"},
    "Ordered": {"Dispatched", "Cancelled"},
    "Dispatched": {"Delivered"},
    "Delivered": {"Confirmed"},
    "Confirmed": set(),
    "Cancelled": set(),
}


class OrderCreate(BaseModel):
    project_id: str
    supplier_id: str
    material_name: str
    category: str
    quantity: float = Field(..., gt=0)
    unit: str
    unit_price: Optional[float] = Field(default=None, ge=0)
    transport_cost: float = Field(default=0.0, ge=0)
    referral_fee_pct: float = Field(default=2.0, ge=0, le=15)
    delivery_notes: str = ""


class QuoteUpdate(BaseModel):
    unit_price: float = Field(..., ge=0)
    transport_cost: float = Field(default=0.0, ge=0)
    delivery_notes: str = ""


class OrderStatusUpdate(BaseModel):
    status: str
    delivery_notes: Optional[str] = None


class OrderConfirm(BaseModel):
    confirmed_quantity: float = Field(..., ge=0)
    delivery_notes: str = ""


@router.post("", status_code=status.HTTP_201_CREATED)
def create_order(payload: OrderCreate, user: CurrentUser = Depends(get_current_user)):
    try:
        supplier = _resource_repo.get_supplier(payload.supplier_id)
    except ResourceNotFoundError:
        raise HTTPException(status_code=404, detail="Supplier not found.")

    subtotal = (payload.unit_price or 0.0) * payload.quantity if payload.unit_price is not None else None
    est_total = round(subtotal + payload.transport_cost, 2) if subtotal is not None else None
    referral_amt = round(est_total * (payload.referral_fee_pct / 100.0), 2) if est_total is not None else 0.0
    order_id = str(uuid.uuid4())
    now_iso = utc_now_iso()
    initial_status = "Quotation Requested"

    with get_conn() as conn:
        conn.execute(
            """INSERT INTO material_orders (
                order_id, project_id, customer_id, supplier_id, material_name, category,
                quantity, unit, unit_price, transport_cost, estimated_total,
                referral_fee_pct, referral_fee_amount, status, delivery_notes,
                confirmed_quantity, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)""",
            (
                order_id, payload.project_id, user.user_id, payload.supplier_id,
                payload.material_name.strip(), payload.category, payload.quantity, payload.unit,
                payload.unit_price, payload.transport_cost, est_total,
                payload.referral_fee_pct, referral_amt, initial_status, payload.delivery_notes,
                now_iso, now_iso,
            ),
        )
        row = conn.execute("SELECT * FROM material_orders WHERE order_id = ?", (order_id,)).fetchone()
    log_audit(user.user_id, "order.create", "material_order", order_id, {"supplier_id": payload.supplier_id})
    create_notification(
        supplier.owner_user_id,
        "New Material Quotation Request",
        f"Request for {payload.quantity} {payload.unit} of {payload.material_name}.",
    )
    return dict(row)


@router.get("")
def list_orders(
    project_id: Optional[str] = Query(default=None),
    as_supplier: bool = Query(default=False),
    user: CurrentUser = Depends(get_current_user),
):
    with get_conn() as conn:
        if user.role == "admin":
            rows = conn.execute("SELECT * FROM material_orders ORDER BY created_at DESC").fetchall()
        elif as_supplier:
            my_supplier_ids = [s.supplier_id for s in _resource_repo.list_suppliers() if s.owner_user_id == user.user_id]
            if not my_supplier_ids:
                return []
            placeholders = ",".join("?" for _ in my_supplier_ids)
            rows = conn.execute(
                f"SELECT * FROM material_orders WHERE supplier_id IN ({placeholders}) ORDER BY created_at DESC",
                my_supplier_ids,
            ).fetchall()
        elif project_id:
            rows = conn.execute(
                "SELECT * FROM material_orders WHERE project_id = ? AND customer_id = ? ORDER BY created_at DESC",
                (project_id, user.user_id),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM material_orders WHERE customer_id = ? ORDER BY created_at DESC",
                (user.user_id,),
            ).fetchall()
    return [dict(r) for r in rows]


@router.patch("/{order_id}/quote")
def submit_quote(order_id: str, payload: QuoteUpdate, user: CurrentUser = Depends(get_current_user)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM material_orders WHERE order_id = ?", (order_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Order not found.")
        try:
            supplier = _resource_repo.get_supplier(row["supplier_id"])
        except ResourceNotFoundError:
            raise HTTPException(status_code=404, detail="Supplier not found.")
        if user.role != "admin" and supplier.owner_user_id != user.user_id:
            raise HTTPException(status_code=403, detail="Only the supplier can submit a quote.")
        est_total = round(payload.unit_price * row["quantity"] + payload.transport_cost, 2)
        ref_amt = round(est_total * ((row["referral_fee_pct"] or 0.0) / 100.0), 2)
        conn.execute(
            """UPDATE material_orders
               SET unit_price = ?, transport_cost = ?, estimated_total = ?, referral_fee_amount = ?,
                   status = 'Quoted', delivery_notes = ?, updated_at = ?
               WHERE order_id = ?""",
            (payload.unit_price, payload.transport_cost, est_total, ref_amt, payload.delivery_notes, utc_now_iso(), order_id),
        )
        updated = conn.execute("SELECT * FROM material_orders WHERE order_id = ?", (order_id,)).fetchone()
    create_notification(row["customer_id"], "Quotation Received", f"Quote ready for {row['material_name']}: ₹{est_total:,.0f}.")
    return dict(updated)


@router.patch("/{order_id}/status")
def update_order_status(order_id: str, payload: OrderStatusUpdate, user: CurrentUser = Depends(get_current_user)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM material_orders WHERE order_id = ?", (order_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Order not found.")
        allowed = VALID_ORDER_STATUS_TRANSITIONS.get(row["status"], set())
        if payload.status not in allowed:
            raise HTTPException(status_code=409, detail=f"Cannot move order from {row['status']} to {payload.status}.")
        is_customer = row["customer_id"] == user.user_id
        is_supplier = False
        try:
            supplier = _resource_repo.get_supplier(row["supplier_id"])
            is_supplier = supplier.owner_user_id == user.user_id
        except ResourceNotFoundError:
            pass
        if user.role != "admin" and not (is_customer or is_supplier):
            raise HTTPException(status_code=403, detail="Not authorized to update this order.")
        conn.execute(
            "UPDATE material_orders SET status = ?, delivery_notes = COALESCE(?, delivery_notes), updated_at = ? WHERE order_id = ?",
            (payload.status, payload.delivery_notes, utc_now_iso(), order_id),
        )
        updated = conn.execute("SELECT * FROM material_orders WHERE order_id = ?", (order_id,)).fetchone()
    log_audit(user.user_id, "order.status", "material_order", order_id, {"status": payload.status})
    return dict(updated)


@router.patch("/{order_id}/confirm")
def confirm_delivery(order_id: str, payload: OrderConfirm, user: CurrentUser = Depends(get_current_user)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM material_orders WHERE order_id = ?", (order_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Order not found.")
        if user.role != "admin" and row["customer_id"] != user.user_id:
            raise HTTPException(status_code=403, detail="Only the customer can confirm received quantity.")
        conn.execute(
            "UPDATE material_orders SET status = 'Confirmed', confirmed_quantity = ?, delivery_notes = ?, updated_at = ? WHERE order_id = ?",
            (payload.confirmed_quantity, payload.delivery_notes or row["delivery_notes"], utc_now_iso(), order_id),
        )
        updated = conn.execute("SELECT * FROM material_orders WHERE order_id = ?", (order_id,)).fetchone()
    return dict(updated)
