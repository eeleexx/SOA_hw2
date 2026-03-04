import time
import uuid
import json
import logging
from datetime import datetime, timezone

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("marketplace")
logging.basicConfig(level=logging.INFO)

SENSITIVE_FIELDS = {"password", "password_hash", "confirm_password"}


def _mask_sensitive(obj):
    if isinstance(obj, dict):
        return {k: "***" if k in SENSITIVE_FIELDS else _mask_sensitive(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_mask_sensitive(i) for i in obj]
    return obj


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        start = time.monotonic()

        request_body = None
        if request.method in ["POST", "PUT", "PATCH", "DELETE"]:
            try:
                body_bytes = await request.body()
                if body_bytes:
                    request_body = _mask_sensitive(json.loads(body_bytes))
            except Exception:
                pass

        # Capture user_id lazily from request state (set by auth dependency after parsing)
        response = await call_next(request)

        duration_ms = round((time.monotonic() - start) * 1000, 2)

        # Try to get user_id if set on request state
        user_id = getattr(request.state, "user_id", None)

        log_entry = {
            "request_id": request_id,
            "method": request.method,
            "endpoint": request.url.path,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
            "user_id": str(user_id) if user_id else None,
            "body": request_body,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        logger.info(json.dumps(log_entry))

        response.headers["X-Request-Id"] = request_id
        return response
