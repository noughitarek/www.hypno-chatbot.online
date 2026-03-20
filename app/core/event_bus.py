"""
Simple synchronous pub/sub event bus.
Modules communicate through events — never via direct imports of each other.

Usage:
    # Publisher (e.g. users module)
    from app.core.event_bus import bus
    bus.emit("user.created", user_id=user.id)

    # Subscriber (e.g. billing module hooks.py)
    from app.core.event_bus import bus
    @bus.on("user.created")
    def handle(user_id, **kwargs):
        ...
"""
from collections import defaultdict
from typing import Callable
import logging

logger = logging.getLogger(__name__)


class EventBus:
    def __init__(self):
        self._handlers: dict[str, list[Callable]] = defaultdict(list)

    def on(self, event: str):
        """Decorator — register a handler for an event."""
        def decorator(fn: Callable) -> Callable:
            self._handlers[event].append(fn)
            logger.debug(f"[EventBus] {fn.__module__}.{fn.__name__} subscribed to '{event}'")
            return fn
        return decorator

    def emit(self, event: str, **payload):
        """Fire an event. All registered handlers are called in registration order."""
        handlers = self._handlers.get(event, [])
        logger.debug(f"[EventBus] emit '{event}' → {len(handlers)} handler(s)")
        for handler in handlers:
            try:
                handler(**payload)
            except Exception:
                logger.exception(f"[EventBus] handler {handler.__name__} raised on '{event}'")

    def listeners(self, event: str) -> list[Callable]:
        return list(self._handlers.get(event, []))

    def clear(self, event: str = None):
        """Remove handlers — useful in tests."""
        if event:
            self._handlers.pop(event, None)
        else:
            self._handlers.clear()


# Singleton
bus = EventBus()
