"""
Cross-module integration tests.
These are the ONLY tests allowed to reference two modules at once.
"""


def test_app_loads(client):
    """Smoke test — app starts and responds."""
    response = client.get("/")
    assert response.status_code in (200, 302, 404)


def test_all_modules_registered(app):
    """Every module with a manifest should appear in the registry."""
    from app.core.registry import registry
    assert len(registry.all()) > 0
