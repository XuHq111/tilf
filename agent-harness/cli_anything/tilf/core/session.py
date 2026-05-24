"""Session management with undo/redo and atomic JSON persistence.

Uses _locked_save_json for atomic file writes (per HARNESS.md session-locking guide).
"""

import json
import os
import sys
from typing import Optional, List
from dataclasses import dataclass, field

from PySide6.QtGui import QImage

from cli_anything.tilf.core.project import Project, create_project, load_project


# ── Atomic JSON save with file locking ──────────────────────────────────

def _locked_save_json(path: str, data: dict, **dump_kwargs) -> None:
    """Atomically write JSON with exclusive file locking."""
    try:
        f = open(path, "r+")
    except FileNotFoundError:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        f = open(path, "w")
    with f:
        _locked = False
        try:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            _locked = True
        except (ImportError, OSError):
            pass  # Windows or unsupported FS — proceed unlocked
        try:
            f.seek(0)
            f.truncate()
            json.dump(data, f, **dump_kwargs)
            f.flush()
        finally:
            if _locked:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


# ── Session ─────────────────────────────────────────────────────────────

UNDO_LIMIT = 50


class Session:
    """Stateful session wrapping a Project with undo/redo support."""

    def __init__(self):
        self.project: Optional[Project] = None
        self.project_path: Optional[str] = None
        self._undo_stack: List[QImage] = []
        self._redo_stack: List[QImage] = []
        self._modified: bool = False
        self.primary_color: str = "#000000"
        self.secondary_color: str = "#FFFFFF"

    # ── Project management ───────────────────────────────────────────

    def new_project(self, width: int = 16, height: int = 16,
                    bg_color: str = "#FFFFFF") -> Project:
        self.project = create_project(width, height, bg_color)
        self.project_path = None
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._modified = False
        return self.project

    def open_project(self, path: str) -> Project:
        self.project = load_project(path)
        self.project_path = path
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._modified = False
        return self.project

    def has_project(self) -> bool:
        return self.project is not None

    def get_project(self) -> Project:
        if self.project is None:
            raise RuntimeError("No project open. Use 'project new' or 'project open' first.")
        return self.project

    # ── Undo/Redo ─────────────────────────────────────────────────────

    def snapshot(self) -> None:
        """Save current state before a mutation (call before modifying the image)."""
        if self.project is None:
            return
        self._undo_stack.append(self.project.image.copy())
        if len(self._undo_stack) > UNDO_LIMIT:
            self._undo_stack.pop(0)
        self._redo_stack.clear()
        self._modified = True

    def undo(self) -> bool:
        """Undo the last operation. Returns True if successful."""
        if not self._undo_stack or self.project is None:
            return False
        self._redo_stack.append(self.project.image.copy())
        self.project.image = self._undo_stack.pop()
        self.project.width = self.project.image.width()
        self.project.height = self.project.image.height()
        self._modified = True
        return True

    def redo(self) -> bool:
        """Redo the last undone operation. Returns True if successful."""
        if not self._redo_stack or self.project is None:
            return False
        self._undo_stack.append(self.project.image.copy())
        self.project.image = self._redo_stack.pop()
        self.project.width = self.project.image.width()
        self.project.height = self.project.image.height()
        self._modified = True
        return True

    def undo_count(self) -> int:
        return len(self._undo_stack)

    def redo_count(self) -> int:
        return len(self._redo_stack)

    # ── Session persistence ───────────────────────────────────────────

    def save_session(self, path: Optional[str] = None) -> str:
        """Save the project to a PNG file and session metadata to a JSON file.

        The PNG is saved alongside a .session.json file that tracks undo state metadata.
        """
        if self.project is None:
            raise RuntimeError("No project to save")

        output_path = path or self.project_path or "tilf_project.png"
        self.project.image.save(output_path, "PNG")
        self.project.file_path = output_path
        self.project_path = output_path

        # Save session metadata
        session_path = output_path + ".session.json"
        metadata = {
            "project_path": output_path,
            "width": self.project.width,
            "height": self.project.height,
            "undo_count": len(self._undo_stack),
            "redo_count": len(self._redo_stack),
            "primary_color": self.primary_color,
            "secondary_color": self.secondary_color,
        }
        _locked_save_json(session_path, metadata, indent=2)

        self.project.is_dirty = False
        self._modified = False
        return output_path

    def load_session(self, png_path: str) -> Project:
        """Load a project from a PNG file and its associated session metadata."""
        self.open_project(png_path)

        session_path = png_path + ".session.json"
        if os.path.exists(session_path):
            with open(session_path, "r") as f:
                metadata = json.load(f)
            self.primary_color = metadata.get("primary_color", "#000000")
            self.secondary_color = metadata.get("secondary_color", "#FFFFFF")

        return self.project

    def get_status(self) -> dict:
        """Get current session status as a dict (for --json output)."""
        if self.project is None:
            return {"status": "no_project"}
        return {
            "status": "open",
            "width": self.project.width,
            "height": self.project.height,
            "total_pixels": self.project.width * self.project.height,
            "file_path": self.project_path,
            "is_dirty": self.project.is_dirty or self._modified,
            "undo_count": len(self._undo_stack),
            "redo_count": len(self._redo_stack),
            "primary_color": self.primary_color,
            "secondary_color": self.secondary_color,
        }
