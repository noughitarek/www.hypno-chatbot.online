from app import create_app
from app.extensions import celery

app = create_app()

# Push app context so tasks can use Flask extensions
app.app_context().push()

# Celery autodiscovers tasks from all registered modules
# Each module's tasks.py is imported by the loader at startup
celery_app = celery
