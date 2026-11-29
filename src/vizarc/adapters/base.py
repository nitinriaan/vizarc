"""
Base Adapter class and shared sanitization helpers for all VizArc rendering backends.
"""

import re
from abc import ABC, abstractmethod
from typing import Any, Dict


def sanitize_id(raw_id: Any, fallback: str = "node") -> str:
    """Convert an arbitrary identifier into a safe alphanumeric/underscore graph ID."""
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "_", str(raw_id or "").strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    if not cleaned:
        return fallback
    if cleaned[0].isdigit():
        return f"n_{cleaned}"
    return cleaned


def escape_label(text: Any) -> str:
    """Escape quotes, backslashes, and control newlines for declarative diagram DSLs."""
    s = str(text or "").replace("\\", "\\\\").replace('"', '\\"')
    return " ".join(s.splitlines()).strip()


class BaseAdapter(ABC):
    @abstractmethod
    def render(self, ir: Dict[str, Any]) -> str:
        """Transforms Canonical Architecture IR into the target diagram format."""
        pass
