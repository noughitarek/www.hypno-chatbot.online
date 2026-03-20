"""
Flask app-level middleware — logs every request with method, path,
status code, duration and request ID.
Registered once in create_app() via register(app).
"""
import time
import logging
from flask import Flask, request, g

logger = logging.getLogger(__name__)


def register(app: Flask):
    @app.before_request
    def _start_timer():
        g.start_time = time.perf_counter()

    @app.after_request
    def _log_request(response):
        duration_ms = (time.perf_counter() - g.get("start_time", time.perf_counter())) * 1000
        request_id  = request.environ.get("HTTP_X_REQUEST_ID", "-")
        logger.info(
            "%s %s %s %.1fms [%s]",
            request.method,
            request.path,
            response.status_code,
            duration_ms,
            request_id,
        )
        return response
