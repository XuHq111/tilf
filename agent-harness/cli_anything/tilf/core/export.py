"""Export project to various image formats.

The real rendering engine is QImage.save() — the same engine Tilf uses.
"""

import os
from typing import Optional

from PySide6.QtGui import QImage, QPainter, QColor

from cli_anything.tilf.core.project import Project


def export_image(project: Project, output_path: str,
                 file_format: str = "PNG",
                 transparent: bool = True) -> dict:
    """Export the project to an image file.

    Args:
        project: The project to export.
        output_path: Output file path.
        file_format: "PNG", "JPEG", or "BMP".
        transparent: Whether to preserve alpha channel (PNG only).

    Returns:
        Dict with output path, format, file size, and dimensions.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    if not transparent and file_format == "PNG":
        # Flatten transparency onto white background
        bg = QImage(project.image.size(), QImage.Format.Format_ARGB32)
        bg.fill(QColor("white"))
        painter = QPainter(bg)
        painter.drawImage(0, 0, project.image)
        painter.end()
        bg.save(output_path, file_format)
    else:
        project.image.save(output_path, file_format)

    file_size = os.path.getsize(output_path)

    return {
        "output": os.path.abspath(output_path),
        "format": file_format,
        "file_size": file_size,
        "width": project.width,
        "height": project.height,
    }
