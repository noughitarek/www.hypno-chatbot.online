"""
Hook system — allows modules to extend or override behaviour pipelines
without importing each other.

Usage:
    # Define a hook point in any service
    from app.core.hooks import hooks
    context = hooks.run("before_order_create", context={"data": data})

    # Any module can register a handler
    from app.core.hooks import hooks
    @hooks.register("before_order_create")
    def add_audit_info(context, **kwargs):
        context["audited_by"] = g.current_user.id
        return context
"""
from collections import defaultdict
from typing import Callable, Any
import logging

logger = logging.getLogger(__name__)


class HookSystem:
    def __init__(self):
        self._hooks: dict[str, list[Callable]] = defaultdict(list)

    def register(self, name: str):
        """Decorator — register a function into a named hook pipeline."""
        def decorator(fn: Callable) -> Callable:
            self._hooks[name].append(fn)
            logger.debug(f"[Hooks] {fn.__module__}.{fn.__name__} registered on '{name}'")
            return fn
        return decorator

    def run(self, name: str, context: dict[str, Any] = None, **kwargs) -> dict[str, Any]:
        """
        Run all handlers for a hook in registration order.
        Each handler receives the context dict and may return a modified version.
        """
        context = context or {}
        for fn in self._hooks.get(name, []):
            try:
                result = fn(context=context, **kwargs)
                if result is not None:
                    context = result
            except Exception:
                logger.exception(f"[Hooks] handler {fn.__name__} raised in '{name}'")
        return context

    def clear(self, name: str = None):
        """Remove hooks — useful in tests."""
        if name:
            self._hooks.pop(name, None)
        else:
            self._hooks.clear()


# Singleton
hooks = HookSystem()
