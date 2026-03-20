from app import create_app
from app.core.middleware.request_id import RequestIDMiddleware
from app.core.middleware.cors import CORSMiddleware

app = create_app()

# WSGI middleware — applied outside-in, RequestID fires first
app.wsgi_app = RequestIDMiddleware(app.wsgi_app)
app.wsgi_app = CORSMiddleware(app.wsgi_app)

if __name__ == "__main__":
    app.run()
