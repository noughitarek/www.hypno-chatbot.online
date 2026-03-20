"""
WSGI middleware — basic CORS headers.
For production use flask-cors instead; this covers simple cases.
"""


class CORSMiddleware:
    def __init__(self, app, origins: list[str] = None):
        self.app = app
        self.origins = origins or ["*"]

    def __call__(self, environ, start_response):
        origin = environ.get("HTTP_ORIGIN", "")
        allow_origin = origin if (origin in self.origins or "*" in self.origins) else ""

        def custom_start_response(status, headers, exc_info=None):
            if allow_origin:
                headers += [
                    ("Access-Control-Allow-Origin", allow_origin),
                    ("Access-Control-Allow-Headers", "Content-Type, Authorization"),
                    ("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS"),
                ]
            return start_response(status, headers, exc_info)

        if environ.get("REQUEST_METHOD") == "OPTIONS":
            custom_start_response("204 No Content", [("Content-Length", "0")])
            return [b""]

        return self.app(environ, custom_start_response)
