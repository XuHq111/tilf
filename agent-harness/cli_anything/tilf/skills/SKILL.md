---
name: "cli-anything-tilf"
description: "CLI harness for Tilf pixel art editor — create, draw, and export pixel art from the command line"
---

# cli-anything-tilf

CLI harness for Tilf, a pixel art editor for creating sprites, icons, and small 2D assets. Operate Tilf from the command line: create pixel art, draw shapes, fill areas, export images, and manage undo/redo state.

## Prerequisites

- Python 3.10+
- PySide6 (Qt for Python — the rendering engine Tilf uses)

Install the CLI:

```bash
cd agent-harness && pip install -e .
```

The command `cli-anything-tilf` will be available in your PATH.

## Command Groups

| Group | Commands | Description |
|-------|----------|-------------|
| `project` | `new`, `open`, `save`, `info` | Canvas lifecycle |
| `draw` | `pixel`, `rect`, `ellipse`, `line`, `fill` | Drawing operations |
| `canvas` | `resize`, `clear`, `shift` | Canvas manipulation |
| `color` | `primary`, `secondary` | Color management |
| `session` | `undo`, `redo`, `status` | Undo/redo and session state |
| `export` | `render` | Export to PNG/JPEG/BMP |

## Usage Examples

### Create and draw

```bash
cli-anything-tilf project new 32 32 --bg "#FFFFFF"
cli-anything-tilf draw rect 2 2 10 10 "#FF0000"
cli-anything-tilf draw fill 5 5 "#0000FF"
cli-anything-tilf export render output.png
```

### Edit an existing image

```bash
cli-anything-tilf --project sprite.png draw pixel 5 10 "#00FF00"
cli-anything-tilf session undo
cli-anything-tilf export render sprite_v2.png
```

### Interactive REPL

```bash
cli-anything-tilf
# tilf> new 16 16
# tilf> pixel 3 3 #FF0000
# tilf> export output.png
# tilf> quit
```

## JSON Output

All commands support `--json` for machine-readable output:

```bash
cli-anything-tilf --json session status
# {"status": "open", "width": 32, "height": 32, ...}
```

## Auto-Save

In one-shot mode, when `--project` is specified, the session is auto-saved after mutations. Use `--dry-run` to suppress:

```bash
cli-anything-tilf --project my.png --dry-run draw pixel 0 0 "#FF0000"
```

## Agent Guidance

- Always use `--json` for programmatic consumption
- Check exit codes: non-zero means error (check stderr for details)
- Commands are idempotent where possible — drawing the same pixel twice is safe
- Use `session status --json` to inspect current state before acting
- The rendering engine is Qt's QImage — output is real PNG/JPEG/BMP, verified via magic bytes
