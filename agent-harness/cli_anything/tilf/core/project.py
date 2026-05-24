"""Canvas lifecycle: create, load, save, and inspect pixel art projects.

All QImage operations require a headless QApplication (see utils.tilf_backend).
"""

import os
from typing import Optional, Tuple
from dataclasses import dataclass, field

from PySide6.QtGui import QImage, QColor, QPainter


@dataclass
class Project:
    """In-memory representation of a Tilf pixel art project."""

    image: QImage
    file_path: Optional[str] = None
    width: int = 16
    height: int = 16
    is_dirty: bool = False

    def __post_init__(self):
        self.width = self.image.width()
        self.height = self.image.height()


def create_project(width: int = 16, height: int = 16,
                   bg_color: str = "#FFFFFF") -> Project:
    """Create a new pixel art canvas.

    Args:
        width: Canvas width in pixels.
        height: Canvas height in pixels.
        bg_color: Background color as hex string (e.g. "#FFFFFF" or "#FF0000FF").

    Returns:
        A new Project with a blank canvas.
    """
    from cli_anything.tilf.utils.tilt_backend import ensure_app
    ensure_app()

    image = QImage(width, height, QImage.Format.Format_ARGB32)
    color = QColor(bg_color)
    image.fill(color)
    return Project(image=image, width=width, height=height)


def load_project(path: str) -> Project:
    """Load a pixel art project from an image file.

    Args:
        path: Path to a PNG, JPEG, or BMP file.

    Returns:
        Project with the loaded image.

    Raises:
        FileNotFoundError: If the file doesn't exist.
        ValueError: If the file cannot be loaded as an image.
    """
    from cli_anything.tilf.utils.tilt_backend import ensure_app
    ensure_app()

    if not os.path.exists(path):
        raise FileNotFoundError(f"File not found: {path}")

    image = QImage(path)
    if image.isNull():
        raise ValueError(f"Failed to load image: {path}")

    image = image.convertToFormat(QImage.Format.Format_ARGB32)
    return Project(image=image, file_path=path)


def save_project(project: Project, path: Optional[str] = None,
                 file_format: str = "PNG") -> str:
    """Save the project image to a file.

    Args:
        project: The project to save.
        path: Output path. Uses project.file_path if None.
        file_format: Image format ("PNG", "JPEG", or "BMP").

    Returns:
        The path where the file was saved.
    """
    output_path = path or project.file_path
    if not output_path:
        raise ValueError("No output path specified")

    # Ensure parent directory exists
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    result = project.image.save(output_path, file_format)
    if not result:
        raise RuntimeError(f"Failed to save image to: {output_path}")

    project.file_path = output_path
    project.is_dirty = False
    return output_path


def get_project_info(project: Project) -> dict:
    """Get metadata about a project.

    Returns:
        Dict with width, height, file_path, is_dirty, and pixel count per color.
    """
    info = {
        "width": project.width,
        "height": project.height,
        "total_pixels": project.width * project.height,
        "file_path": project.file_path,
        "is_dirty": project.is_dirty,
    }
    return info


def resize_project(project: Project, new_width: int, new_height: int,
                   bg_color: str = "#FFFFFF") -> Project:
    """Resize the canvas, cropping or padding as needed.

    Args:
        project: The project to resize.
        new_width: New canvas width.
        new_height: New canvas height.
        bg_color: Color for new padding areas.

    Returns:
        The same project object (mutated in place).
    """
    new_image = QImage(new_width, new_height, QImage.Format.Format_ARGB32)
    new_image.fill(QColor(bg_color))

    painter = QPainter(new_image)
    copy_w = min(project.width, new_width)
    copy_h = min(project.height, new_height)
    painter.drawImage(0, 0, project.image, 0, 0, copy_w, copy_h)
    painter.end()

    project.image = new_image
    project.width = new_width
    project.height = new_height
    project.is_dirty = True
    return project


def clear_project(project: Project, bg_color: str = "#FFFFFF") -> Project:
    """Fill the entire canvas with a color.

    Args:
        project: The project to clear.
        bg_color: Fill color as hex string.

    Returns:
        The same project object (mutated in place).
    """
    project.image.fill(QColor(bg_color))
    project.is_dirty = True
    return project
