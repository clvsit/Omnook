"""Novel Studio: local outline-first AI writing workspace."""

from .routes import register_novel_routes, start_novel, stop_novel

__all__ = ["register_novel_routes", "start_novel", "stop_novel"]
