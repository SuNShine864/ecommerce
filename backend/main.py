import os
import sqlite3
import logging

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

import metrics
from logging_config import setup_logging
from observability import observability_middleware

setup_logging()

from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException,Query
from fastapi.staticfiles import StaticFiles
from auth import router as auth_router
from cart import router as cart_router
from db import get_conn

app=FastAPI(title="Product Catalogue API")

app.include_router(auth_router)
app.include_router(cart_router)

app.middleware("http")(observability_middleware)

@app.exception_handler(sqlite3.Error)
async def handle_db_error(request: Request, exc: sqlite3.Error):
    metrics.DB_ERRORS.inc()
    logging.getLogger("app.db").error("database_error", exc_info=exc,
                                      extra={"error_type": type(exc).__name__})
    return JSONResponse(status_code=500, content={"detail": "Database error"})


@app.get("/metrics", include_in_schema=False)
def prometheus_metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# Failure-demo endpoints exist only when explicitly enabled.
if os.environ.get("ENABLE_DEBUG_ENDPOINTS") == "1":
    from debug import router as debug_router
    app.include_router(debug_router)

BASE_SELECT = """
    SELECT p.id,p.name, p.description,p.price,p.image_url,p.stock,
        c.name AS category
    FROM products p JOIN categories c ON c.id = p.category_id
""" 
@app.get("/api/products")
def list_products(
    q:Optional[str] =Query(None,max_length=100,description="Search in name/description"),
    category:Optional[str] = Query(None, max_length=50),
    min_price: Optional[float] = Query(None, ge=0),
    max_price: Optional[float] = Query(None, ge=0),
):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(status_code=400, detail="min_price cannot exceed max_price")
    sql, params, where = BASE_SELECT, [], []
    if q:
        where.append("(p.name LIKE ? OR p.description LIKE ?)")
        params += [f"%{q}%", f"%{q}%"]
    if category:
        where.append("c.name = ?")
        params.append(category)
    if min_price is not None:
        where.append("p.price >= ?")
        params.append(min_price)
    if max_price is not None:
        where.append("p.price <= ?")
        params.append(max_price)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY p.id"
    
    conn = get_conn()
    rows = conn.execute(sql, params).fetchall()   # parameterised = safe from SQL injection
    conn.close()
    return [dict(r) for r in rows]

@app.get("/api/products/{product_id}")
def get_product(product_id: int):
    conn = get_conn()
    row = conn.execute(BASE_SELECT + " WHERE p.id = ?", (product_id,)).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return dict(row)

@app.get("/api/categories")
def list_categories():
    conn = get_conn()
    rows = conn.execute("SELECT name FROM categories ORDER BY name").fetchall()
    conn.close()
    return [r["name"] for r in rows]

IMAGES = Path(__file__).parent / "images"
app.mount("/images", StaticFiles(directory=IMAGES), name="images")
FRONTEND = Path(__file__).parent.parent / "frontend"
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")