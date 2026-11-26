import contextvars
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

# Holds the id of the request currently being handled. Every log line picks it up automatically.
request_id_var = contextvars.ContextVar("request_id", default="-")

# Attributes every LogRecord already has; anything else came from `extra={...}`.
_STANDARD = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {"message", "asctime", "taskName"}

# Defence in depth: even if someone logs these keys by mistake, the value is masked.
_SENSITIVE = {"password", "token", "authorization", "cookie", "set-cookie", "secret", "password_hash"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        for key, value in record.__dict__.items():
            if key in _STANDARD or key.startswith("_"):
                continue
            data[key] = "[REDACTED]" if key.lower() in _SENSITIVE else value
        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)
        return json.dumps(data, default=str)


def setup_logging():
    level = os.environ.get("LOG_LEVEL", "INFO").upper()
    log_dir = Path(__file__).parent / "logs"
    log_dir.mkdir(exist_ok=True)

    formatter = JsonFormatter()
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    file = logging.FileHandler(log_dir / "app.log", encoding="utf-8")
    file.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers = [console, file]
    root.setLevel(level)

    # Uvicorn's plain-text access log would duplicate our structured request log.
    logging.getLogger("uvicorn.access").disabled = True
    for name in ("uvicorn", "uvicorn.error"):
        lg = logging.getLogger(name)
        lg.handlers = []
        lg.propagate = True