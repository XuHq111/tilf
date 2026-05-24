"""cli-anything-tilf — CLI harness for the Tilf pixel art editor.

Usage:
    cli-anything-tilf                    # Enter REPL mode
    cli-anything-tilf project new 32 32  # Create a 32x32 canvas
    cli-anything-tilf --json status      # Get status as JSON
"""

import json
import os
import sys
from typing import Optional

import click

# QApplication must be initialized before any QImage operations.
# We do this lazily via the backend module when first needed.

_repl_mode: bool = False
_session: Optional["Session"] = None


def get_session() -> "Session":
    """Get or create the global session singleton."""
    global _session
    if _session is None:
        from cli_anything.tilf.core.session import Session
        _session = Session()
    return _session


def get_skin() -> "ReplSkin":
    from cli_anything.tilf.utils.repl_skin import ReplSkin
    return ReplSkin("tilf", version="1.0.0")


def _fmt_json(data: dict) -> str:
    return json.dumps(data, indent=2, default=str)


def _ensure_project():
    sess = get_session()
    if not sess.has_project():
        raise click.UsageError("No project open. Use 'project new' or 'project open' first.")


# ── Main CLI group ──────────────────────────────────────────────────────

@click.group(invoke_without_command=True)
@click.option("--json", "use_json", is_flag=True, help="Output as JSON")
@click.option("--project", "project_path", type=str, default=None,
              help="Path to project file (.png)")
@click.option("--dry-run", "dry_run", is_flag=True, default=False,
              help="Run command without saving changes to disk")
@click.pass_context
def cli(ctx, use_json, project_path, dry_run):
    """cli-anything-tilf — CLI harness for the Tilf pixel art editor.

    Operate Tilf from the command line: create pixel art, draw shapes,
    fill areas, export images, and manage undo/redo state.

    \b
    Examples:
      cli-anything-tilf                           # REPL mode
      cli-anything-tilf project new 32 32         # 32x32 canvas
      cli-anything-tilf draw pixel 10 10 red      # Draw a red pixel
      cli-anything-tilf --json status             # Status as JSON
      cli-anything-tilf export render output.png  # Export to PNG
    """
    ctx.ensure_object(dict)
    ctx.obj["use_json"] = use_json
    ctx.obj["project_path"] = project_path
    ctx.obj["dry_run"] = dry_run

    # Load project if specified
    if project_path and not _session:
        sess = get_session()
        sess.load_session(project_path)

    # No subcommand → enter REPL
    if ctx.invoked_subcommand is None:
        global _repl_mode
        _repl_mode = True
        ctx.invoke(repl, project_path=project_path)


@cli.result_callback()
def auto_save_on_exit(result, use_json, project_path, dry_run, **kwargs):
    """Auto-save session after one-shot commands."""
    if _repl_mode:
        return
    if dry_run:
        return
    sess = get_session()
    if sess.has_project() and sess._modified and sess.project_path:
        try:
            sess.save_session()
        except Exception as e:
            click.echo(f"Warning: Auto-save failed: {e}", err=True)


# ── Error handler ───────────────────────────────────────────────────────

def handle_error(msg: str, use_json: bool = False):
    """Print an error and exit."""
    if use_json:
        click.echo(_fmt_json({"error": msg}))
    else:
        skin = get_skin()
        skin.error(msg)
    sys.exit(1)


# ── REPL command ────────────────────────────────────────────────────────

@cli.command("repl")
@click.argument("project_path", required=False)
@click.pass_context
def repl(ctx, project_path):
    """Enter interactive REPL mode."""
    skin = get_skin()
    skin.print_banner()

    sess = get_session()

    if project_path:
        try:
            sess.load_session(project_path)
            skin.success(f"Loaded: {project_path}")
        except Exception as e:
            skin.error(str(e))

    pt_session = skin.create_prompt_session()

    # Build commands dict for help
    commands = {
        "new W H [color]": "Create a new canvas",
        "open PATH": "Open an image file",
        "save [PATH]": "Save project",
        "info": "Show project info",
        "pixel X Y COLOR": "Draw a pixel",
        "rect X1 Y1 X2 Y2 COLOR": "Draw a rectangle",
        "ellipse X1 Y1 X2 Y2 COLOR": "Draw an ellipse",
        "line X1 Y1 X2 Y2 COLOR": "Draw a line",
        "fill X Y COLOR": "Flood fill",
        "shift DIR": "Shift image (left/right/up/down)",
        "clear [COLOR]": "Clear canvas",
        "primary COLOR": "Set primary color",
        "secondary COLOR": "Set secondary color",
        "status": "Show session status",
        "undo": "Undo last operation",
        "redo": "Redo last undo",
        "export PATH [FORMAT] [--no-alpha]": "Export to image",
        "resize W H": "Resize canvas",
        "help": "Show this help",
        "quit": "Exit REPL",
    }

    while True:
        try:
            proj_name = os.path.basename(sess.project_path or "")
            modified = sess.project.is_dirty if sess.project else False
            line = skin.get_input(pt_session, project_name=proj_name or "no project",
                                  modified=modified)

            if not line:
                continue
            if line in ("quit", "exit", "q"):
                break
            if line == "help":
                skin.help(commands)
                continue

            _handle_repl_command(line, sess, skin, ctx)
        except KeyboardInterrupt:
            print()
            continue
        except EOFError:
            break

    skin.print_goodbye()


def _handle_repl_command(line: str, sess, skin, ctx):
    """Parse and execute a single REPL command."""
    parts = line.strip().split()
    if not parts:
        return

    cmd = parts[0].lower()
    args = parts[1:]
    use_json = ctx.obj.get("use_json", False)

    try:
        if cmd == "new":
            w = int(args[0]) if args else 16
            h = int(args[1]) if len(args) > 1 else w
            color = args[2] if len(args) > 2 else "#FFFFFF"
            sess.new_project(w, h, color)
            skin.success(f"Created {w}x{h} canvas with background {color}")

        elif cmd == "open":
            if not args:
                skin.error("Usage: open PATH")
                return
            sess.open_project(args[0])
            skin.success(f"Opened: {args[0]} ({sess.project.width}x{sess.project.height})")

        elif cmd == "save":
            path = args[0] if args else None
            out = sess.save_session(path)
            skin.success(f"Saved: {out}")

        elif cmd == "info":
            p = sess.get_project()
            info = {
                "width": str(p.width), "height": str(p.height),
                "pixels": str(p.width * p.height),
                "file": p.file_path or "(none)",
                "dirty": str(p.is_dirty),
            }
            if use_json:
                click.echo(_fmt_json(info))
            else:
                skin.status_block(info, "Project Info")

        elif cmd == "pixel":
            if len(args) < 3:
                skin.error("Usage: pixel X Y COLOR")
                return
            x, y = int(args[0]), int(args[1])
            color = args[2]
            sess.snapshot()
            ok = _draw_cmd(sess, "pixel", x, y, color)
            if ok:
                skin.success(f"Pixel ({x},{y}) = {color}")
            else:
                skin.error(f"Pixel ({x},{y}) is out of bounds")

        elif cmd in ("rect", "ellipse", "line"):
            if len(args) < 5:
                skin.error(f"Usage: {cmd} X1 Y1 X2 Y2 COLOR")
                return
            x1, y1, x2, y2 = int(args[0]), int(args[1]), int(args[2]), int(args[3])
            color = args[4]
            sess.snapshot()
            _draw_cmd(sess, cmd, x1, y1, x2, y2, color)
            skin.success(f"{cmd.title()} drawn from ({x1},{y1}) to ({x2},{y2})")

        elif cmd == "fill":
            if len(args) < 3:
                skin.error("Usage: fill X Y COLOR")
                return
            x, y, color = int(args[0]), int(args[1]), args[2]
            sess.snapshot()
            count = _draw_cmd(sess, "fill", x, y, color)
            skin.success(f"Filled {count} pixels with {color}")

        elif cmd == "shift":
            if not args:
                skin.error("Usage: shift DIR (left/right/up/down)")
                return
            sess.snapshot()
            from cli_anything.tilf.core.draw import shift_image
            shift_image(sess.get_project(), args[0].lower(), sess.secondary_color)
            skin.success(f"Shifted {args[0]}")

        elif cmd == "clear":
            color = args[0] if args else sess.secondary_color
            sess.snapshot()
            from cli_anything.tilf.core.project import clear_project
            clear_project(sess.get_project(), color)
            skin.success("Canvas cleared")

        elif cmd == "primary":
            if args:
                sess.primary_color = args[0]
                skin.success(f"Primary color = {args[0]}")
            else:
                skin.info(f"Primary: {sess.primary_color}")

        elif cmd == "secondary":
            if args:
                sess.secondary_color = args[0]
                skin.success(f"Secondary color = {args[0]}")
            else:
                skin.info(f"Secondary: {sess.secondary_color}")

        elif cmd == "status":
            status = sess.get_status()
            if use_json:
                click.echo(_fmt_json(status))
            else:
                skin.status_block(status, "Session Status")

        elif cmd == "undo":
            if sess.undo():
                skin.success(f"Undo ({sess.undo_count()} states available)")
            else:
                skin.warning("Nothing to undo")

        elif cmd == "redo":
            if sess.redo():
                skin.success(f"Redo ({sess.redo_count()} states available)")
            else:
                skin.warning("Nothing to redo")

        elif cmd == "export":
            if not args:
                skin.error("Usage: export PATH [FORMAT] [--no-alpha]")
                return
            path = args[0]
            fmt = "PNG"
            transparent = True
            for a in args[1:]:
                if a.upper() in ("PNG", "JPEG", "BMP", "JPG"):
                    fmt = "JPEG" if a.upper() in ("JPG", "JPEG") else a.upper()
                if a == "--no-alpha":
                    transparent = False
            from cli_anything.tilf.core.export import export_image
            result = export_image(sess.get_project(), path, fmt, transparent)
            if use_json:
                click.echo(_fmt_json(result))
            else:
                skin.success(f"Exported: {result['output']} ({result['file_size']:,} bytes, "
                            f"{result['width']}x{result['height']}, {result['format']})")

        elif cmd == "resize":
            if len(args) < 2:
                skin.error("Usage: resize W H")
                return
            w, h = int(args[0]), int(args[1])
            sess.snapshot()
            from cli_anything.tilf.core.project import resize_project
            resize_project(sess.get_project(), w, h, sess.secondary_color)
            skin.success(f"Resized to {w}x{h}")

        else:
            skin.error(f"Unknown command: {cmd}. Type 'help' for available commands.")

    except (ValueError, IndexError) as e:
        skin.error(f"Invalid arguments: {e}")
    except Exception as e:
        skin.error(f"Error: {e}")


def _draw_cmd(sess, cmd_name, *args):
    """Execute a drawing command from core.draw."""
    from cli_anything.tilf.core import draw
    project = sess.get_project()

    if cmd_name == "pixel":
        return draw.draw_pixel(project, *args)
    elif cmd_name == "rect":
        draw.draw_rect(project, *args)
    elif cmd_name == "ellipse":
        draw.draw_ellipse(project, *args)
    elif cmd_name == "line":
        draw.draw_line(project, *args)
    elif cmd_name == "fill":
        return draw.flood_fill(project, *args)


# ── project command group ───────────────────────────────────────────────

@cli.group()
def project():
    """Create, open, and save pixel art projects."""
    pass


@project.command("new")
@click.argument("width", type=int, default=16)
@click.argument("height", type=int, default=16)
@click.option("--bg", "bg_color", default="#FFFFFF",
              help="Background color (hex, e.g. #FFFFFF)")
@click.pass_context
def project_new(ctx, width, height, bg_color):
    """Create a new pixel art canvas."""
    sess = get_session()
    proj = sess.new_project(width, height, bg_color)
    info = {"width": proj.width, "height": proj.height, "bg_color": bg_color}
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json(info))
    else:
        click.echo(f"Created {width}x{height} canvas with background {bg_color}")


@project.command("open")
@click.argument("path", type=click.Path(exists=True))
@click.pass_context
def project_open(ctx, path):
    """Open an existing image file."""
    sess = get_session()
    proj = sess.open_project(path)
    info = {"width": proj.width, "height": proj.height, "file": path}
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json(info))
    else:
        click.echo(f"Opened {path} ({proj.width}x{proj.height})")


@project.command("save")
@click.argument("path", type=str, required=False)
@click.pass_context
def project_save(ctx, path):
    """Save the current project."""
    sess = get_session()
    _ensure_project()
    out = sess.save_session(path)
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json({"saved": out}))
    else:
        click.echo(f"Saved: {out}")


@project.command("info")
@click.pass_context
def project_info(ctx):
    """Show project metadata."""
    sess = get_session()
    _ensure_project()
    proj = sess.get_project()
    info = {
        "width": proj.width, "height": proj.height,
        "total_pixels": proj.width * proj.height,
        "file_path": proj.file_path,
        "is_dirty": proj.is_dirty,
    }
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json(info))
    else:
        for k, v in info.items():
            click.echo(f"{k}: {v}")


# ── draw command group ──────────────────────────────────────────────────

@cli.group()
def draw():
    """Draw pixels, shapes, and fill areas."""
    pass


@draw.command("pixel")
@click.argument("x", type=int)
@click.argument("y", type=int)
@click.argument("color", type=str)
@click.pass_context
def draw_pixel(ctx, x, y, color):
    """Draw a single pixel at (X, Y) with COLOR."""
    sess = get_session()
    _ensure_project()
    sess.snapshot()
    from cli_anything.tilf.core.draw import draw_pixel as _draw_pixel
    ok = _draw_pixel(sess.get_project(), x, y, color)
    if ok:
        result = {"x": x, "y": y, "color": color}
        if ctx.obj.get("use_json"):
            click.echo(_fmt_json(result))
        else:
            click.echo(f"Pixel ({x},{y}) = {color}")
    else:
        handle_error(f"Pixel ({x},{y}) out of bounds ({sess.project.width}x{sess.project.height})",
                     ctx.obj.get("use_json"))


@draw.command("rect")
@click.argument("x1", type=int)
@click.argument("y1", type=int)
@click.argument("x2", type=int)
@click.argument("y2", type=int)
@click.argument("color", type=str)
@click.pass_context
def draw_rect(ctx, x1, y1, x2, y2, color):
    """Draw a stroked rectangle from (X1,Y1) to (X2,Y2)."""
    sess = get_session()
    _ensure_project()
    sess.snapshot()
    from cli_anything.tilf.core.draw import draw_rect as _draw_rect
    _draw_rect(sess.get_project(), x1, y1, x2, y2, color)
    result = {"shape": "rect", "x1": x1, "y1": y1, "x2": x2, "y2": y2, "color": color}
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json(result))
    else:
        click.echo(f"Rectangle from ({x1},{y1}) to ({x2},{y2}) in {color}")


@draw.command("ellipse")
@click.argument("x1", type=int)
@click.argument("y1", type=int)
@click.argument("x2", type=int)
@click.argument("y2", type=int)
@click.argument("color", type=str)
@click.pass_context
def draw_ellipse(ctx, x1, y1, x2, y2, color):
    """Draw a stroked ellipse inscribed in the rectangle (X1,Y1)-(X2,Y2)."""
    sess = get_session()
    _ensure_project()
    sess.snapshot()
    from cli_anything.tilf.core.draw import draw_ellipse as _draw_ellipse
    _draw_ellipse(sess.get_project(), x1, y1, x2, y2, color)
    result = {"shape": "ellipse", "x1": x1, "y1": y1, "x2": x2, "y2": y2, "color": color}
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json(result))
    else:
        click.echo(f"Ellipse from ({x1},{y1}) to ({x2},{y2}) in {color}")


@draw.command("line")
@click.argument("x1", type=int)
@click.argument("y1", type=int)
@click.argument("x2", type=int)
@click.argument("y2", type=int)
@click.argument("color", type=str)
@click.pass_context
def draw_line(ctx, x1, y1, x2, y2, color):
    """Draw a line from (X1,Y1) to (X2,Y2)."""
    sess = get_session()
    _ensure_project()
    sess.snapshot()
    from cli_anything.tilf.core.draw import draw_line as _draw_line
    _draw_line(sess.get_project(), x1, y1, x2, y2, color)
    result = {"shape": "line", "x1": x1, "y1": y1, "x2": x2, "y2": y2, "color": color}
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json(result))
    else:
        click.echo(f"Line from ({x1},{y1}) to ({x2},{y2}) in {color}")


@draw.command("fill")
@click.argument("x", type=int)
@click.argument("y", type=int)
@click.argument("color", type=str)
@click.pass_context
def draw_fill(ctx, x, y, color):
    """Flood fill starting at (X,Y) with COLOR."""
    sess = get_session()
    _ensure_project()
    sess.snapshot()
    from cli_anything.tilf.core.draw import flood_fill
    count = flood_fill(sess.get_project(), x, y, color)
    result = {"x": x, "y": y, "color": color, "pixels_filled": count}
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json(result))
    else:
        click.echo(f"Filled {count} pixels with {color}")


# ── canvas command group ────────────────────────────────────────────────

@cli.group()
def canvas():
    """Resize, clear, and shift the canvas."""
    pass


@canvas.command("resize")
@click.argument("width", type=int)
@click.argument("height", type=int)
@click.option("--bg", "bg_color", default="#FFFFFF", help="Background color for new area")
@click.pass_context
def canvas_resize(ctx, width, height, bg_color):
    """Resize the canvas."""
    sess = get_session()
    _ensure_project()
    sess.snapshot()
    from cli_anything.tilf.core.project import resize_project
    resize_project(sess.get_project(), width, height, bg_color)
    result = {"width": width, "height": height}
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json(result))
    else:
        click.echo(f"Resized to {width}x{height}")


@canvas.command("clear")
@click.option("--bg", "bg_color", default="#FFFFFF", help="Fill color")
@click.pass_context
def canvas_clear(ctx, bg_color):
    """Clear the canvas with a background color."""
    sess = get_session()
    _ensure_project()
    sess.snapshot()
    from cli_anything.tilf.core.project import clear_project
    clear_project(sess.get_project(), bg_color)
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json({"cleared": True, "color": bg_color}))
    else:
        click.echo(f"Canvas cleared with {bg_color}")


@canvas.command("shift")
@click.argument("direction", type=click.Choice(["left", "right", "up", "down"]))
@click.pass_context
def canvas_shift(ctx, direction):
    """Shift the image 1 pixel in a direction."""
    sess = get_session()
    _ensure_project()
    sess.snapshot()
    from cli_anything.tilf.core.draw import shift_image
    shift_image(sess.get_project(), direction, sess.secondary_color)
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json({"shifted": direction}))
    else:
        click.echo(f"Shifted {direction}")


# ── color command group ─────────────────────────────────────────────────

@cli.group()
def color():
    """Manage primary and secondary colors."""
    pass


@color.command("primary")
@click.argument("hex_color", type=str, required=False)
@click.pass_context
def color_primary(ctx, hex_color):
    """Get or set the primary (foreground) color."""
    sess = get_session()
    if hex_color:
        sess.primary_color = hex_color
    result = {"primary_color": sess.primary_color}
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json(result))
    else:
        click.echo(f"Primary: {sess.primary_color}")


@color.command("secondary")
@click.argument("hex_color", type=str, required=False)
@click.pass_context
def color_secondary(ctx, hex_color):
    """Get or set the secondary (background) color."""
    sess = get_session()
    if hex_color:
        sess.secondary_color = hex_color
    result = {"secondary_color": sess.secondary_color}
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json(result))
    else:
        click.echo(f"Secondary: {sess.secondary_color}")


# ── session command group ───────────────────────────────────────────────

@cli.group()
def session():
    """Undo, redo, and session status."""
    pass


@session.command("undo")
@click.pass_context
def session_undo(ctx):
    """Undo the last drawing operation."""
    sess = get_session()
    _ensure_project()
    if sess.undo():
        result = {"undone": True, "undo_count": sess.undo_count()}
        if ctx.obj.get("use_json"):
            click.echo(_fmt_json(result))
        else:
            click.echo(f"Undo ({sess.undo_count()} states available)")
    else:
        handle_error("Nothing to undo", ctx.obj.get("use_json"))


@session.command("redo")
@click.pass_context
def session_redo(ctx):
    """Redo the last undone operation."""
    sess = get_session()
    _ensure_project()
    if sess.redo():
        result = {"redone": True, "redo_count": sess.redo_count()}
        if ctx.obj.get("use_json"):
            click.echo(_fmt_json(result))
        else:
            click.echo(f"Redo ({sess.redo_count()} states available)")
    else:
        handle_error("Nothing to redo", ctx.obj.get("use_json"))


@session.command("status")
@click.pass_context
def session_status(ctx):
    """Show session status."""
    sess = get_session()
    status = sess.get_status()
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json(status))
    else:
        for k, v in status.items():
            click.echo(f"{k}: {v}")


# ── export command group ────────────────────────────────────────────────

@cli.group()
def export():
    """Export the project to image files."""
    pass


@export.command("render")
@click.argument("output_path", type=str)
@click.option("--format", "file_format", default="PNG",
              type=click.Choice(["PNG", "JPEG", "BMP"]),
              help="Output image format")
@click.option("--no-alpha", "no_alpha", is_flag=True, default=False,
              help="Flatten transparency (PNG only)")
@click.pass_context
def export_render(ctx, output_path, file_format, no_alpha):
    """Export the project to an image file."""
    sess = get_session()
    _ensure_project()
    from cli_anything.tilf.core.export import export_image
    result = export_image(sess.get_project(), output_path, file_format,
                          transparent=not no_alpha)
    if ctx.obj.get("use_json"):
        click.echo(_fmt_json(result))
    else:
        click.echo(f"Exported: {result['output']} "
                   f"({result['file_size']:,} bytes, "
                   f"{result['width']}x{result['height']}, "
                   f"{result['format']})")


# ── Entry point ─────────────────────────────────────────────────────────

def main():
    """Entry point for console_scripts."""
    cli(standalone_mode=False)


if __name__ == "__main__":
    cli()
