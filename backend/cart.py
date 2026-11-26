from contextlib import closing

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth import get_current_user
from db import get_conn

import logging
import metrics

router = APIRouter(prefix="/api/cart", tags=["cart"])

logger = logging.getLogger("app.cart")

class AddItem(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=99)
    # No price field on purpose: prices only ever come from the products table.


class UpdateItem(BaseModel):
    quantity: int = Field(ge=1, le=99)


def get_or_create_cart(conn, user_id: int) -> int:
    conn.execute("INSERT OR IGNORE INTO carts (user_id) VALUES (?)", (user_id,))
    return conn.execute("SELECT id FROM carts WHERE user_id = ?", (user_id,)).fetchone()["id"]


def cart_view(conn, user_id: int) -> dict:
    rows = conn.execute("""
        SELECT ci.id AS item_id, p.id AS product_id, p.name, p.image_url,
               p.price, p.stock, ci.quantity
        FROM cart_items ci
        JOIN carts c    ON c.id = ci.cart_id
        JOIN products p ON p.id = ci.product_id
        WHERE c.user_id = ?
        ORDER BY ci.id""", (user_id,)).fetchall()
    items = [dict(r) for r in rows]
    for i in items:
        i["line_total"] = round(i["price"] * i["quantity"], 2)
    return {
        "items": items,
        "item_count": sum(i["quantity"] for i in items),
        "total": round(sum(i["line_total"] for i in items), 2),
    }


def owned_item(conn, item_id: int, user_id: int):
    """Fetch a cart item only if it belongs to this user's cart."""
    row = conn.execute("""
        SELECT ci.id, p.stock
        FROM cart_items ci
        JOIN carts c    ON c.id = ci.cart_id
        JOIN products p ON p.id = ci.product_id
        WHERE ci.id = ? AND c.user_id = ?""", (item_id, user_id)).fetchone()
    if row is None:
        # 404, not 403: don't reveal that someone else's item with this id exists.
        raise HTTPException(status_code=404, detail="Cart item not found")
    return row


@router.get("")
def get_cart(user=Depends(get_current_user)):
    with closing(get_conn()) as conn:
        return cart_view(conn, user["id"])


@router.post("/items", status_code=201)
def add_item(body: AddItem, user=Depends(get_current_user)):
    with closing(get_conn()) as conn:
        product = conn.execute("SELECT id, stock FROM products WHERE id = ?",
                               (body.product_id,)).fetchone()
        if product is None:
            raise HTTPException(status_code=404, detail="Product not found")
        cart_id = get_or_create_cart(conn, user["id"])
        existing = conn.execute(
            "SELECT id, quantity FROM cart_items WHERE cart_id = ? AND product_id = ?",
            (cart_id, body.product_id)).fetchone()
        new_qty = body.quantity + (existing["quantity"] if existing else 0)
        if new_qty > product["stock"]:
            raise HTTPException(status_code=409, detail=f"Only {product['stock']} in stock")
        if existing:
            conn.execute("UPDATE cart_items SET quantity = ? WHERE id = ?", (new_qty, existing["id"]))
        else:
            conn.execute("INSERT INTO cart_items (cart_id, product_id, quantity) VALUES (?, ?, ?)",
                         (cart_id, body.product_id, new_qty))
        conn.commit()
        metrics.CART_OPERATIONS.labels("add").inc()
        metrics.CART_ITEMS_ADDED.inc(body.quantity)
        logger.info("cart_item_added", extra={"user_id": user["id"], "product_id": body.product_id,
                                              "quantity": body.quantity})
        return cart_view(conn, user["id"])


@router.put("/items/{item_id}")
def update_item(item_id: int, body: UpdateItem, user=Depends(get_current_user)):
    with closing(get_conn()) as conn:
        item = owned_item(conn, item_id, user["id"])
        if body.quantity > item["stock"]:
            raise HTTPException(status_code=409, detail=f"Only {item['stock']} in stock")
        conn.execute("UPDATE cart_items SET quantity = ? WHERE id = ?", (body.quantity, item_id))
        conn.commit()
        metrics.CART_OPERATIONS.labels("update").inc()
        logger.info("cart_item_updated", extra={"user_id": user["id"], "item_id": item_id,
                                                "quantity": body.quantity})
        return cart_view(conn, user["id"])


@router.delete("/items/{item_id}")
def remove_item(item_id: int, user=Depends(get_current_user)):
    with closing(get_conn()) as conn:
        owned_item(conn, item_id, user["id"])
        conn.execute("DELETE FROM cart_items WHERE id = ?", (item_id,))
        conn.commit()
        metrics.CART_OPERATIONS.labels("remove").inc()
        logger.info("cart_item_removed", extra={"user_id": user["id"], "item_id": item_id})
        return cart_view(conn, user["id"])