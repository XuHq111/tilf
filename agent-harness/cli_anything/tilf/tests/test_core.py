"""Unit tests for cli-anything-tilf core modules.

Tests use synthetic data with no external dependencies beyond PySide6.
QApplication is initialized lazily by the backend module.
"""

import os
import sys
import tempfile
import pytest

# Ensure the agent-harness directory is on sys.path for imports
_harness_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _harness_dir not in sys.path:
    sys.path.insert(0, _harness_dir)

import cli_anything.tilf.utils.tilt_backend as backend


@pytest.fixture(autouse=True)
def _ensure_qt():
    """Initialize headless QApplication before each test."""
    backend.ensure_app()


# ── project.py tests ──────────────────────────────────────────────────

class TestCreateProject:
    def test_create_default(self):
        from cli_anything.tilf.core.project import create_project
        proj = create_project()
        assert proj.width == 16
        assert proj.height == 16
        assert proj.image.format().name == "Format_ARGB32"

    def test_create_custom_size(self):
        from cli_anything.tilf.core.project import create_project
        proj = create_project(32, 24, "#FF0000")
        assert proj.width == 32
        assert proj.height == 24
        # Verify background color
        assert proj.image.pixelColor(0, 0).name() == "#ff0000"

    def test_create_large_canvas(self):
        from cli_anything.tilf.core.project import create_project
        proj = create_project(256, 256)
        assert proj.width == 256
        assert proj.height == 256


class TestLoadSaveProject:
    def test_save_and_load_png(self, tmp_path):
        from cli_anything.tilf.core.project import create_project, save_project, load_project
        proj = create_project(8, 8, "#00FF00")
        out = tmp_path / "test.png"
        save_project(proj, str(out))
        assert out.exists()
        assert out.stat().st_size > 0

        proj2 = load_project(str(out))
        assert proj2.width == 8
        assert proj2.height == 8
        # Verify a pixel is green
        assert proj2.image.pixelColor(0, 0).name() == "#00ff00"

    def test_load_nonexistent_file(self):
        from cli_anything.tilf.core.project import load_project
        with pytest.raises(FileNotFoundError):
            load_project("/nonexistent/path.png")

    def test_load_invalid_file(self, tmp_path):
        from cli_anything.tilf.core.project import load_project
        invalid = tmp_path / "invalid.png"
        invalid.write_text("not an image")
        with pytest.raises(ValueError):
            load_project(str(invalid))


class TestProjectInfo:
    def test_info_keys(self):
        from cli_anything.tilf.core.project import create_project, get_project_info
        proj = create_project(10, 20)
        info = get_project_info(proj)
        assert info["width"] == 10
        assert info["height"] == 20
        assert info["total_pixels"] == 200
        assert info["file_path"] is None
        assert info["is_dirty"] is False


class TestResizeProject:
    def test_resize_larger(self):
        from cli_anything.tilf.core.project import create_project, resize_project
        proj = create_project(4, 4, "#FF0000")
        resize_project(proj, 8, 8, "#0000FF")
        assert proj.width == 8
        assert proj.height == 8
        # Original content preserved at (0,0)
        assert proj.image.pixelColor(0, 0).name() == "#ff0000"
        # New area is blue
        assert proj.image.pixelColor(7, 7).name() == "#0000ff"

    def test_resize_smaller(self):
        from cli_anything.tilf.core.project import create_project, resize_project
        proj = create_project(8, 8, "#FF0000")
        resize_project(proj, 4, 4, "#0000FF")
        assert proj.width == 4
        assert proj.height == 4
        assert proj.image.pixelColor(0, 0).name() == "#ff0000"


class TestClearProject:
    def test_clear(self):
        from cli_anything.tilf.core.project import create_project, clear_project
        proj = create_project(4, 4, "#FF0000")
        clear_project(proj, "#00FF00")
        assert proj.image.pixelColor(0, 0).name() == "#00ff00"
        assert proj.is_dirty is True


# ── draw.py tests ─────────────────────────────────────────────────────

class TestDrawPixel:
    def test_in_bounds(self):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.draw import draw_pixel
        proj = create_project(4, 4, "#FFFFFF")
        ok = draw_pixel(proj, 2, 2, "#FF0000")
        assert ok is True
        assert proj.image.pixelColor(2, 2).name() == "#ff0000"
        assert proj.is_dirty is True

    def test_out_of_bounds(self):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.draw import draw_pixel
        proj = create_project(4, 4)
        ok = draw_pixel(proj, 10, 10, "#FF0000")
        assert ok is False


class TestDrawRect:
    def test_rect_pixels_on_border(self):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.draw import draw_rect
        proj = create_project(8, 8, "#FFFFFF")
        draw_rect(proj, 1, 1, 4, 4, "#FF0000")
        # Border pixel at (1,1)
        assert proj.image.pixelColor(1, 1).name() == "#ff0000"
        # Interior pixel (2,2) should NOT be red (stroke only)
        assert proj.image.pixelColor(2, 2).name() != "#ff0000"


class TestDrawEllipse:
    def test_ellipse_draws_something(self):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.draw import draw_ellipse
        proj = create_project(8, 8, "#FFFFFF")
        draw_ellipse(proj, 1, 1, 6, 6, "#FF0000")
        # At least some pixels should be red
        colors_found = False
        for x in range(8):
            for y in range(8):
                if proj.image.pixelColor(x, y).name() == "#ff0000":
                    colors_found = True
                    break
        assert colors_found, "No red pixels found after drawing ellipse"


class TestDrawLine:
    def test_line_endpoints(self):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.draw import draw_line
        proj = create_project(8, 8, "#FFFFFF")
        draw_line(proj, 0, 0, 5, 0, "#FF0000")
        assert proj.image.pixelColor(0, 0).name() == "#ff0000"
        assert proj.image.pixelColor(5, 0).name() == "#ff0000"


class TestFloodFill:
    def test_fill_area(self):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.draw import flood_fill
        proj = create_project(4, 4, "#FFFFFF")
        count = flood_fill(proj, 0, 0, "#FF0000")
        assert count == 16
        assert proj.image.pixelColor(0, 0).name() == "#ff0000"

    def test_fill_same_color_noop(self):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.draw import flood_fill
        proj = create_project(4, 4, "#FF0000")
        count = flood_fill(proj, 0, 0, "#FF0000")
        assert count == 0


class TestShiftImage:
    def test_shift_right(self):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.draw import shift_image, draw_pixel
        proj = create_project(4, 4, "#FFFFFF")
        draw_pixel(proj, 0, 0, "#FF0000")
        shift_image(proj, "right", "#FFFFFF")
        # Pixel moved from (0,0) to (1,0)
        assert proj.image.pixelColor(1, 0).name() == "#ff0000"
        assert proj.image.pixelColor(0, 0).name() == "#ffffff"


class TestGetPixel:
    def test_get_pixel_color(self):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.draw import get_pixel, draw_pixel
        proj = create_project(4, 4, "#FF0000")
        assert get_pixel(proj, 0, 0) == "#ff0000"

    def test_get_pixel_out_of_bounds(self):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.draw import get_pixel
        proj = create_project(4, 4)
        with pytest.raises(ValueError):
            get_pixel(proj, 10, 10)


# ── session.py tests ──────────────────────────────────────────────────

class TestSession:
    def test_new_project(self):
        from cli_anything.tilf.core.session import Session
        sess = Session()
        proj = sess.new_project(8, 8, "#FF0000")
        assert sess.has_project()
        assert proj.width == 8
        assert proj.height == 8

    def test_snapshot_and_undo(self):
        from cli_anything.tilf.core.session import Session
        from cli_anything.tilf.core.draw import draw_pixel
        sess = Session()
        sess.new_project(4, 4, "#FFFFFF")

        # Draw a pixel with snapshot
        sess.snapshot()
        draw_pixel(sess.get_project(), 0, 0, "#FF0000")
        assert sess.get_project().image.pixelColor(0, 0).name() == "#ff0000"

        # Undo
        assert sess.undo() is True
        assert sess.get_project().image.pixelColor(0, 0).name() == "#ffffff"

    def test_undo_nothing(self):
        from cli_anything.tilf.core.session import Session
        sess = Session()
        sess.new_project(4, 4)
        assert sess.undo() is False

    def test_redo(self):
        from cli_anything.tilf.core.session import Session
        from cli_anything.tilf.core.draw import draw_pixel
        sess = Session()
        sess.new_project(4, 4, "#FFFFFF")

        sess.snapshot()
        draw_pixel(sess.get_project(), 0, 0, "#FF0000")
        sess.undo()
        assert sess.get_project().image.pixelColor(0, 0).name() == "#ffffff"

        assert sess.redo() is True
        assert sess.get_project().image.pixelColor(0, 0).name() == "#ff0000"

    def test_redo_nothing(self):
        from cli_anything.tilf.core.session import Session
        sess = Session()
        sess.new_project(4, 4)
        assert sess.redo() is False

    def test_save_and_load_session(self, tmp_path):
        from cli_anything.tilf.core.session import Session
        sess = Session()
        sess.new_project(8, 8, "#00FF00")
        out = tmp_path / "test.png"
        sess.save_session(str(out))

        assert out.exists()
        session_json = tmp_path / "test.png.session.json"
        assert session_json.exists()

        # Load into new session
        sess2 = Session()
        sess2.load_session(str(out))
        assert sess2.get_project().width == 8
        assert sess2.get_project().height == 8

    def test_undo_limit(self):
        from cli_anything.tilf.core.session import Session, UNDO_LIMIT
        sess = Session()
        sess.new_project(4, 4, "#FFFFFF")

        # Push more than UNDO_LIMIT snapshots
        for i in range(UNDO_LIMIT + 10):
            sess.snapshot()
        # undo stack should not exceed UNDO_LIMIT
        assert sess.undo_count() <= UNDO_LIMIT

    def test_get_status_no_project(self):
        from cli_anything.tilf.core.session import Session
        sess = Session()
        assert sess.get_status()["status"] == "no_project"

    def test_get_status_with_project(self):
        from cli_anything.tilf.core.session import Session
        sess = Session()
        sess.new_project(16, 16)
        status = sess.get_status()
        assert status["status"] == "open"
        assert status["width"] == 16


# ── export.py tests ───────────────────────────────────────────────────

class TestExport:
    def test_export_png_transparent(self, tmp_path):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.export import export_image
        proj = create_project(8, 8, "#FF0000")
        out = tmp_path / "output.png"
        result = export_image(proj, str(out), "PNG", transparent=True)
        assert os.path.exists(result["output"])
        assert result["file_size"] > 0
        assert result["format"] == "PNG"
        # Verify PNG magic bytes
        with open(result["output"], "rb") as f:
            assert f.read(8) == b"\x89PNG\r\n\x1a\n"

    def test_export_png_no_alpha(self, tmp_path):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.export import export_image
        proj = create_project(8, 8, "#FF0000")
        out = tmp_path / "output_flat.png"
        result = export_image(proj, str(out), "PNG", transparent=False)
        assert os.path.exists(result["output"])
        assert result["file_size"] > 0

    def test_export_jpeg(self, tmp_path):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.export import export_image
        proj = create_project(8, 8, "#FF0000")
        out = tmp_path / "output.jpg"
        result = export_image(proj, str(out), "JPEG", transparent=False)
        assert os.path.exists(result["output"])
        assert result["file_size"] > 0
        # Verify JPEG magic bytes
        with open(result["output"], "rb") as f:
            assert f.read(2) == b"\xff\xd8"

    def test_export_bmp(self, tmp_path):
        from cli_anything.tilf.core.project import create_project
        from cli_anything.tilf.core.export import export_image
        proj = create_project(8, 8, "#FF0000")
        out = tmp_path / "output.bmp"
        result = export_image(proj, str(out), "BMP", transparent=False)
        assert os.path.exists(result["output"])
        assert result["file_size"] > 0
        # Verify BMP magic bytes
        with open(result["output"], "rb") as f:
            assert f.read(2) == b"BM"
