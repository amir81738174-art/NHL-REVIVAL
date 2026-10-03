"""Handlers are declared once and a fresh aiogram Router is built per Dispatcher.

aiogram routers can be attached to only one dispatcher; tests and restarts create several.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aiogram import Router


class RouteTable:
    def __init__(self, name: str) -> None:
        self.name = name
        self._routes: list[tuple[str, tuple[Any, ...], Callable]] = []

    def message(self, *filters: Any) -> Callable[[Callable], Callable]:
        return self._add("message", filters)

    def callback_query(self, *filters: Any) -> Callable[[Callable], Callable]:
        return self._add("callback_query", filters)

    def _add(self, kind: str, filters: tuple[Any, ...]) -> Callable[[Callable], Callable]:
        def decorator(func: Callable) -> Callable:
            self._routes.append((kind, filters, func))
            return func

        return decorator

    def build(self) -> Router:
        router = Router(name=self.name)
        for kind, filters, func in self._routes:
            getattr(router, kind).register(func, *filters)
        return router
