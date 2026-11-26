import logging
import re
import time
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

import metrics
from logging_config import request_id_var

logger = logging.getLogger("app.request")

STATIC_LABEL = "static_or_unmatched"
_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def route_label(request: Request) -> str:
    """Use the route template (/api/products/{product_id}), not the raw path.
    Otherwise every product id would create a new metric series (label explosion)."""
    route = request.scope.get("route")
    return route.path if isinstance(route, APIRoute) else STATIC_LABEL


async def observability_middleware(request: Request, call_next):
    if request.url.path == "/metrics":          # don't count Prometheus' own scrapes
        return await call_next(request)

    incoming = request.headers.get("x-request-id", "")
    request_id = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex[:16]
    token = request_id_var.set(request_id)
    metrics.HTTP_IN_PROGRESS.inc()
    start = time.perf_counter()
    try:
        try:
            response = await call_next(request)
        except Exception:
            metrics.UNHANDLED.inc()
            logger.exception("unhandled_exception",
                             extra={"method": request.method, "path": request.url.path})
            response = JSONResponse({"detail": "Internal server error"}, status_code=500)

        duration = time.perf_counter() - start
        status = response.status_code
        endpoint = route_label(request)
        method = request.method

        metrics.HTTP_REQUESTS.labels(method, endpoint, status).inc()
        metrics.HTTP_LATENCY.labels(method, endpoint).observe(duration)
        if status >= 400:
            metrics.HTTP_ERRORS.labels(method, endpoint, status).inc()

        response.headers["X-Request-ID"] = request_id

        if status >= 500:
            level = logging.ERROR
        elif status >= 400:
            level = logging.WARNING
        elif endpoint == STATIC_LABEL:
            level = logging.DEBUG               # keep CSS/JS/image requests out of the log
        else:
            level = logging.INFO
        # Only method and path are logged: never headers, cookies, bodies or query strings.
        logger.log(level, "request_completed", extra={
            "method": method, "path": request.url.path, "endpoint": endpoint,
            "status": status, "duration_ms": round(duration * 1000, 1),
            "client": request.client.host if request.client else None,
        })
        return response
    finally:
        metrics.HTTP_IN_PROGRESS.dec()
        request_id_var.reset(token)