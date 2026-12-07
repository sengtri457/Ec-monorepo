import json
import logging
import time
import uuid
from django.conf import settings
from django.utils import timezone

request_logger = logging.getLogger("ec.request")


class RequestIDMiddleware:
    """Propagate X-Request-ID correlation header and emit structured JSON request logs."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        req_id = (request.META.get("HTTP_X_REQUEST_ID") or "").strip() or uuid.uuid4().hex
        request.request_id = req_id
        start = time.monotonic()
        response = self.get_response(request)
        duration_ms = round((time.monotonic() - start) * 1000, 2)
        response["X-Request-ID"] = req_id

        log_record = {
            "timestamp": timezone.now().isoformat(),
            "level": "INFO",
            "service": getattr(settings, "SERVICE_NAME", "notification-service"),
            "request_id": req_id,
            "method": request.method,
            "path": request.path,
            "status": response.status_code,
            "duration_ms": duration_ms,
        }
        request_logger.info(json.dumps(log_record))
        return response
