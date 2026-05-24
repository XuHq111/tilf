# Tilf — Agent Harness SOP

## Software Overview

Tilf (Tiny Elf) is a pixel art editor built with PySide6 for creating sprites, icons, and small 2D assets. It has no headless mode, no CLI, and no scripting interface — it's a pure GUI application.

## Backend Analysis

### Engine
- **Qt (PySide6)**: All rendering is done via `QImage` (ARGB32 format) and `QPainter`.
- No external backend exists — the "engine" is the Python code itself.

### Data Model
- **Canvas**: `QImage` object — width × height pixels, ARGB32 format with alpha channel.
- **File formats**: PNG (with/without transparency), JPEG, BMP.
- **State**: `AppState` — dirty flag, file path, primary/secondary colors, current tool.
- **Undo/Redo**: `QImage.copy()` snapshot stack, capped at 50 entries (`HISTORY_LIMIT`).

### CLAUDE.md Summary
Refer to the project's `CLAUDE.md` for architecture details. The CLI harness will import the existing `Canvas` and tool classes where possible, and use `QImage`/`QPainter` directly for operations that don't need GUI interaction.

## CLI Strategy

### Why no external backend?
Tilf is a self-contained Python application. There is no separate rendering engine to call via subprocess. The "real software" IS the Python modules in this project. The CLI harness therefore:
1. Imports the project's `Canvas`, `AppState`, and tool classes when available
2. Falls back to direct `QImage`/`QPainter` operations when GUI tool classes don't apply
3. Runs a headless `QApplication` instance for Qt operations

### Architecture
```
agent-harness/
└── cli_anything/tilf/
    ├── tilf_cli.py      # Click-based CLI with REPL
    ├── core/
    │   ├── project.py   # Canvas creation, loading, saving
    │   ├── session.py   # Stateful session with undo/redo
    │   └── export.py    # Rendering to PNG/JPEG/BMP
    ├── utils/
    │   ├── tilf_backend.py  # Headless QApplication management
    │   └── repl_skin.py     # Unified REPL skin
    └── tests/
        ├── TEST.md
        ├── test_core.py
        └── test_full_e2e.py
```

## Command Groups

| Group | Commands | Description |
|-------|----------|-------------|
| `project` | `new`, `open`, `save`, `info` | Canvas lifecycle |
| `draw` | `pixel`, `rect`, `ellipse`, `line`, `fill` | Drawing operations |
| `canvas` | `resize`, `clear`, `shift` | Canvas manipulation |
| `color` | `primary`, `secondary` | Color management |
| `session` | `undo`, `redo`, `status`, `history` | Undo/redo and session state |
| `export` | `render` | Export to image formats |

## Key Design Decisions

1. **Headless Qt**: `QApplication(sys.argv)` with no GUI — enough for `QImage`/`QPainter` operations.
2. **Import existing tools when possible**: The CLI imports `Canvas` and tool classes from the project for undo-capable operations.
3. **Session persistence**: JSON file with project path, undo count, canvas dimensions. Uses `_locked_save_json` for atomic writes.
4. **Auto-save**: One-shot commands auto-save the session. `--dry-run` suppresses it.
5. **JSON output**: All commands support `--json` for machine consumption.
