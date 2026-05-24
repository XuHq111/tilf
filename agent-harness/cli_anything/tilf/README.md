# cli-anything-tilf

CLI harness for [Tilf](https://github.com/danterolle/tilf) — a pixel art editor for creating sprites, icons, and small 2D assets.

## Prerequisites

- Python 3.10+
- PySide6 (installed automatically via pip)

Tilf has no external backend — the rendering engine (QImage/QPainter) is provided by PySide6 itself. The CLI operates on QImage directly, the same engine Tilf uses.

## Installation

```bash
cd agent-harness
pip install -e .
```

Verify:

```bash
cli-anything-tilf --help
```

## Quick Start

```bash
# Create a 32x32 canvas and draw a red rectangle
cli-anything-tilf project new 32 32
cli-anything-tilf draw rect 2 2 10 10 "#FF0000"
cli-anything-tilf export render output.png

# One-shot with auto-save
cli-anything-tilf --project my_sprite.png draw pixel 5 5 "#FF0000"

# Interactive REPL
cli-anything-tilf
```

## Command Groups

| Group | Description |
|-------|-------------|
| `project` | Create, open, save projects |
| `draw` | Draw pixels, rectangles, ellipses, lines, flood fill |
| `canvas` | Resize, clear, shift the canvas |
| `color` | Manage primary and secondary colors |
| `session` | Undo, redo, status |
| `export` | Render to PNG, JPEG, BMP |

## JSON Output

All commands support `--json` for machine-readable output:

```bash
cli-anything-tilf --json session status
# {"status": "open", "width": 32, "height": 32, ...}
```

## Auto-Save

In one-shot mode, the session is auto-saved after mutations when `--project` is specified. Use `--dry-run` to suppress the save.

## Running Tests

```bash
cd agent-harness
python -m pytest cli_anything/tilf/tests/ -v
```

With subprocess tests against installed command:

```bash
CLI_ANYTHING_FORCE_INSTALLED=1 python -m pytest cli_anything/tilf/tests/ -v -s
```
