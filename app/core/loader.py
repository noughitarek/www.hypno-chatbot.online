"""
Module loader — the heart of the auto-discovery system.

On startup, load_all_modules() scans app/modules/, resolves dependency order,
and for each module imports the optional contract files:
  models/   → imported so SQLAlchemy Base sees all mappers
  hooks.py  → decorators register themselves on import
  tasks.py  → Celery tasks register themselves on import
  routes.py → must expose `bp` (Blueprint), registered on the app
  commands.py → must expose `cli_group` (click.Group), added to flask CLI
"""
import importlib
import logging
from pathlib import Path
from flask import Flask

from app.core.registry import registry, ModuleInfo

logger = logging.getLogger(__name__)

MODULES_DIR = Path(__file__).parent.parent / "modules"


def load_all_modules(app: Flask):
    manifests = _collect_manifests()
    if not manifests:
        logger.warning("[Loader] No modules found in %s", MODULES_DIR)
        return

    ordered = _topological_sort(manifests)
    logger.info(f"[Loader] Loading modules: {ordered}")

    for name in ordered:
        _load_module(app, name, manifests[name])


# ── Discovery ─────────────────────────────────────────────────────────────────

def _collect_manifests() -> dict[str, dict]:
    manifests = {}
    for mod_dir in sorted(MODULES_DIR.iterdir()):
        if not mod_dir.is_dir() or mod_dir.name.startswith("_"):
            continue
        try:
            m = importlib.import_module(f"app.modules.{mod_dir.name}.manifest")
            manifest = getattr(m, "MODULE", None)
            if manifest and manifest.get("enabled", True):
                manifests[mod_dir.name] = manifest
        except ModuleNotFoundError:
            logger.debug(f"[Loader] {mod_dir.name} has no manifest.py — skipped")
    return manifests


def _topological_sort(manifests: dict[str, dict]) -> list[str]:
    """Kahn's algorithm — raises on circular dependencies."""
    deps = {name: set(m.get("depends", [])) for name, m in manifests.items()}
    order, queue = [], [n for n, d in deps.items() if not d]

    while queue:
        node = queue.pop(0)
        order.append(node)
        for name, d in deps.items():
            d.discard(node)
            if not d and name not in order and name not in queue:
                queue.append(name)

    remaining = [n for n in deps if n not in order]
    if remaining:
        raise RuntimeError(f"[Loader] Circular dependency or missing module: {remaining}")

    return order


# ── Per-module wiring ──────────────────────────────────────────────────────────

def _load_module(app: Flask, name: str, manifest: dict):
    base = f"app.modules.{name}"

    # 1. Register in registry
    registry.register(ModuleInfo(
        name=name,
        version=manifest.get("version", "0.0.1"),
        depends=manifest.get("depends", []),
        enabled=manifest.get("enabled", True),
        meta=manifest.get("meta", {}),
    ))

    # 2. Models — import triggers SQLAlchemy mapper registration
    _try_import(f"{base}.models")

    # 3. Hooks — decorators self-register on import
    _try_import(f"{base}.hooks")

    # 4. Tasks — Celery decorators self-register on import
    _try_import(f"{base}.tasks")

    # 5. Routes — register Blueprint on app
    routes_mod = _try_import(f"{base}.routes")
    if routes_mod and hasattr(routes_mod, "bp"):
        app.register_blueprint(routes_mod.bp)
        logger.debug(f"[Loader] {name}: blueprint registered")

    # 6. CLI commands — add click Group to Flask CLI
    commands_mod = _try_import(f"{base}.commands")
    if commands_mod and hasattr(commands_mod, "cli_group"):
        app.cli.add_command(commands_mod.cli_group, name=name)
        logger.debug(f"[Loader] {name}: CLI group registered as 'flask {name}'")

    logger.info(f"[Loader] ✓ {name} ({manifest.get('version', '?')})")


def _try_import(dotted_path: str):
    try:
        return importlib.import_module(dotted_path)
    except ModuleNotFoundError:
        return None
    except Exception:
        logger.exception(f"[Loader] Failed to import {dotted_path}")
        return None
