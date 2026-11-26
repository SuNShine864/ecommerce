from prometheus_client import Counter, Gauge, Histogram

# ---- Generic HTTP metrics ----
HTTP_REQUESTS = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"])
HTTP_ERRORS = Counter(
    "http_request_errors_total", "HTTP responses with status >= 400", ["method", "endpoint", "status"])
HTTP_LATENCY = Histogram(
    "http_request_duration_seconds", "Request latency in seconds", ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10))
HTTP_IN_PROGRESS = Gauge("http_requests_in_progress", "Requests currently being handled")

# ---- Failure metrics ----
UNHANDLED = Counter("unhandled_exceptions_total", "Unexpected exceptions that reached the middleware")
DB_ERRORS = Counter("db_errors_total", "Database errors")

# ---- Application-specific metrics ----
AUTH_EVENTS = Counter("auth_events_total", "Authentication events", ["event", "result"])
CART_OPERATIONS = Counter("cart_operations_total", "Completed cart operations", ["operation"])
CART_ITEMS_ADDED = Counter("cart_items_added_total", "Product units added to carts")

# Create the labelled series up front so dashboards show 0 instead of "no data".
for _op in ("add", "update", "remove"):
    CART_OPERATIONS.labels(_op)