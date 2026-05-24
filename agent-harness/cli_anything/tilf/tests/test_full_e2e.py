"""E2E tests for cli-anything-tilf.

Tests the full pipeline: create project → draw → export → verify output.
Includes CLI subprocess tests that invoke the installed command.

To run with installed command:
    CLI_ANYTHING_FORCE_INSTALLED=1 python -m pytest cli_anything/tilf/tests/test_full_e2e.py -v -s
"""

import json
import os
import sys
import subprocess
import tempfile

# Ensure the agent-harness directory is on sys.path
_harness_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _harness_dir not in sys.path:
    sys.path.insert(0, _harness_dir)

import cli_anything.tilf.utils.tilt_backend as backend


def _resolve_cli(name):
    """Resolve installed CLI command; falls back to python -m for dev."""
    import shutil
    force = os.environ.get("CLI_ANYTHING_FORCE_INSTALLED", "").strip() == "1"
    path = shutil.which(name)
    if path:
        print(f"[_resolve_cli] Using installed command: {path}")
        return [path]
    if force:
        raise RuntimeError(f"{name} not found in PATH. Install with: pip install -e .")
    module = name.replace("cli-anything-", "cli_anything.") + "." + name.split("-")[-1] + "_cli"
    print(f"[_resolve_cli] Falling back to: {sys.executable} -m {module}")
    return [sys.executable, "-m", module]


# ── E2E with direct API ────────────────────────────────────────────────

class TestWorkflowCreateAndDraw:
    """Workflow: create a canvas, draw shapes, export."""

    def test_create_draw_export(self, tmp_path):
        backend.ensure_app()

        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.draw import draw_pixel, draw_rect, flood_fill
        from cli_anything.tilf.core.export import export_image

        # Create 16x16 canvas
        proj = create_project(16, 16, "#FFFFFF")

        # Draw red rectangle border
        draw_rect(proj, 2, 2, 10, 10, "#FF0000")

        # Fill center with blue
        count = flood_fill(proj, 5, 5, "#0000FF")
        assert count > 0

        # Draw a pixel at corner
        draw_pixel(proj, 0, 0, "#00FF00")

        # Export
        out = tmp_path / "sprite.png"
        result = export_image(proj, str(out), "PNG", transparent=True)

        # Verify
        assert os.path.exists(result["output"])
        assert result["width"] == 16
        assert result["height"] == 16

        # Verify PNG format
        with open(result["output"], "rb") as f:
            assert f.read(8) == b"\x89PNG\r\n\x1a\n"

        # Print artifact path for manual inspection
        print(f"\n  PNG: {result['output']} ({result['file_size']:,} bytes)")


class TestWorkflowUndoRedo:
    """Workflow: draw, undo, redo, save."""

    def test_undo_redo_workflow(self, tmp_path):
        backend.ensure_app()

        from cli_anything.tilf.core.session import Session
        from cli_anything.tilf.core.draw import draw_pixel

        sess = Session()
        sess.new_project(8, 8, "#FFFFFF")

        # Draw pixel
        sess.snapshot()
        draw_pixel(sess.get_project(), 3, 3, "#FF0000")
        assert sess.get_project().image.pixelColor(3, 3).name() == "#ff0000"

        # Undo
        assert sess.undo()
        assert sess.get_project().image.pixelColor(3, 3).name() == "#ffffff"

        # Redo
        assert sess.redo()
        assert sess.get_project().image.pixelColor(3, 3).name() == "#ff0000"

        # Save
        out = tmp_path / "undo_test.png"
        sess.save_session(str(out))
        assert out.exists()

        print(f"\n  PNG: {out} ({out.stat().st_size:,} bytes)")


class TestWorkflowExportFormats:
    """Workflow: export to multiple formats."""

    def test_export_all_formats(self, tmp_path):
        backend.ensure_app()

        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.draw import draw_rect
        from cli_anything.tilf.core.export import export_image

        proj = create_project(16, 16, "#FFFFFF")
        draw_rect(proj, 0, 0, 15, 15, "#FF0000")

        formats = {
            "PNG": b"\x89PNG\r\n\x1a\n",
            "JPEG": b"\xff\xd8",
            "BMP": b"BM",
        }

        for fmt, magic in formats.items():
            ext = "jpg" if fmt == "JPEG" else fmt.lower()
            out = tmp_path / f"test.{ext}"
            result = export_image(proj, str(out), fmt, transparent=(fmt == "PNG"))
            assert os.path.exists(result["output"])
            assert result["file_size"] > 0
            with open(result["output"], "rb") as f:
                assert f.read(len(magic)) == magic
            print(f"\n  {fmt}: {result['output']} ({result['file_size']:,} bytes)")


# ── CLI Subprocess Tests ────────────────────────────────────────────────

class TestCLISubprocess:
    CLI_BASE = _resolve_cli("cli-anything-tilf")

    def _run(self, args, check=True):
        return subprocess.run(
            self.CLI_BASE + args,
            capture_output=True, text=True,
            check=check,
        )

    def test_help(self):
        result = self._run(["--help"])
        assert result.returncode == 0
        assert "Usage:" in result.stdout

    def test_project_new_json(self, tmp_path):
        result = self._run(["--json", "project", "new", "32", "24", "--bg", "#FF0000"])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["width"] == 32
        assert data["height"] == 24

    def test_draw_pixel_json(self, tmp_path):
        # Each subprocess invocation is independent — must use --project to load state.
        # Create a starter PNG file via the direct API, then operate via CLI.
        import cli_anything.tilf.utils.tilt_backend as backend
        backend.ensure_app()
        from cli_anything.tilf.core.project import create_project, save_project

        proj_path = tmp_path / "starter.png"
        proj = create_project(8, 8, "#FFFFFF")
        save_project(proj, str(proj_path))

        result = self._run(["--json", "--dry-run", "--project", str(proj_path),
                            "draw", "pixel", "3", "3", "#FF0000"])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["x"] == 3
        assert data["y"] == 3
        assert data["color"] == "#FF0000"

    def test_full_workflow(self, tmp_path):
        """Complete workflow via CLI subprocess: new → draw → export."""
        import cli_anything.tilf.utils.tilt_backend as backend
        backend.ensure_app()
        from cli_anything.tilf.core.project import create_project, save_project

        proj_path = tmp_path / "sprite.png"
        proj = create_project(16, 16, "#FFFFFF")
        save_project(proj, str(proj_path))

        out_path = tmp_path / "output.png"

        # Draw rectangle (via --project to load the file)
        result = self._run(["--json", "--project", str(proj_path),
                            "draw", "rect", "2", "2", "8", "8", "#FF0000"])
        assert result.returncode == 0

        # Draw fill
        result = self._run(["--json", "--project", str(proj_path),
                            "draw", "fill", "4", "4", "#0000FF"])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["pixels_filled"] > 0

        # Export
        result = self._run([
            "--json", "--project", str(proj_path),
            "export", "render", str(out_path),
            "--format", "PNG"
        ])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert os.path.exists(data["output"])
        assert data["file_size"] > 0
        assert data["width"] == 16
        assert data["height"] == 16

        # Verify PNG magic bytes
        with open(data["output"], "rb") as f:
            assert f.read(8) == b"\x89PNG\r\n\x1a\n"

        print(f"\n  PNG: {data['output']} ({data['file_size']:,} bytes)")

    def test_session_status_json(self, tmp_path):
        import cli_anything.tilf.utils.tilt_backend as backend
        backend.ensure_app()
        from cli_anything.tilf.core.project import create_project, save_project

        proj_path = tmp_path / "status_test.png"
        proj = create_project(8, 8, "#FFFFFF")
        save_project(proj, str(proj_path))

        result = self._run(["--json", "--project", str(proj_path), "session", "status"])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["status"] == "open"
        assert data["width"] == 8
        assert data["height"] == 8
