"""
Per-route rate limiting decorator backed by Redis cache.

Usage:
    from app.core.middleware.rate_limit import rate_limit

    @rate_limit(max_calls=10, period=60)
    def my_view(): ...
"""
from functools import wraps
from flask import request, abort
from app.extensions import cache


def rate_limit(max_calls: int, period: int):
    """
    max_calls: maximum requests allowed in the window
    period:    window duration in seconds
    """
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            key = f"rl:{request.remote_addr}:{request.endpoint}"
            count = cache.get(key)

            if count is None:
                cache.set(key, 1, timeout=period)
            elif count >= max_calls:
                abort(429)
            else:
                cache.set(key, count + 1, timeout=period)

            return f(*args, **kwargs)
        return decorated
    return decorator
