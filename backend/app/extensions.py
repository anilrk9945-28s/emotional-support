import time
from collections import defaultdict, deque
from functools import wraps
from flask import request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_cors import CORS

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
cors = CORS()

try:
    from flask_limiter import Limiter
    from flask_limiter.util import get_remote_address

    limiter = Limiter(key_func=get_remote_address, default_limits=["300 per minute"])
    HAS_FLASK_LIMITER = True
except ImportError:
    HAS_FLASK_LIMITER = False

    class _SimpleInMemoryLimiter:
        """Minimal sliding-window rate limiter fallback when Flask-Limiter is absent."""

        def __init__(self):
            self.enabled = True
            self._buckets = defaultdict(deque)

        def init_app(self, app):
            self.enabled = app.config.get("RATELIMIT_ENABLED", True)

        def _parse_limit(self, limit_str: str):
            # e.g., "10 per minute", "30 per hour"
            parts = limit_str.strip().lower().split()
            count = int(parts[0])
            unit = parts[2] if len(parts) >= 3 else "minute"
            seconds = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}.get(unit, 60)
            return count, seconds

        def limit(self, limit_str: str):
            max_calls, window_sec = self._parse_limit(limit_str)

            def decorator(fn):
                @wraps(fn)
                def wrapper(*args, **kwargs):
                    if not self.enabled:
                        return fn(*args, **kwargs)
                    now = time.monotonic()
                    key = f"{fn.__qualname__}:{request.remote_addr or 'local'}"
                    dq = self._buckets[key]
                    while dq and now - dq[0] > window_sec:
                        dq.popleft()
                    if len(dq) >= max_calls:
                        return jsonify({
                            "error": "Too many requests. Please slow down and try again shortly."
                        }), 429
                    dq.append(now)
                    return fn(*args, **kwargs)

                return wrapper

            return decorator

    limiter = _SimpleInMemoryLimiter()
