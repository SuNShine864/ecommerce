import time

from fastapi import APIRouter, Query

from db import get_conn

router = APIRouter(prefix="/api/debug", tags=["debug"])


@router.get("/error")
def unexpected_error():
    raise RuntimeError("Controlled failure for the monitoring demo")


@router.get("/db-error")
def database_error():
    conn = get_conn()
    try:
        conn.execute("SELECT * FROM table_that_does_not_exist")   # raises sqlite3.OperationalError
    finally:
        conn.close()


@router.get("/slow")
def slow(seconds: float = Query(1.5, ge=0, le=10)):
    time.sleep(seconds)
    return {"slept": seconds}