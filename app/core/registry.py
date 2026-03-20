"""
Runtime registry — holds metadata for every loaded module.
Query this at runtime to know which modules are active.
"""
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ModuleInfo:
    name: str
    version: str
    depends: list[str] = field(default_factory=list)
    enabled: bool = True
    meta: dict[str, Any] = field(default_factory=dict)


class ModuleRegistry:
    def __init__(self):
        self._modules: dict[str, ModuleInfo] = {}

    def register(self, info: ModuleInfo):
        self._modules[info.name] = info

    def get(self, name: str) -> ModuleInfo | None:
        return self._modules.get(name)

    def all(self) -> list[ModuleInfo]:
        return list(self._modules.values())

    def is_loaded(self, name: str) -> bool:
        return name in self._modules

    def __contains__(self, name: str) -> bool:
        return self.is_loaded(name)


# Singleton — import this everywhere
registry = ModuleRegistry()
