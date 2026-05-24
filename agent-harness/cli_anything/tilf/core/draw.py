"""Drawing operations on the pixel canvas.

All operations modify the project image in place and mark it dirty.
"""

from PySide6.QtGui import QImage, QPainter, QPen, QColor
from PySide6.QtCore import QRect, QPoint

from cli_anything.tilf.core.project import Project


def draw_pixel(project: Project, x: int, y: int, color: str) -> bool:
    """Set a single pixel to a color.

    Args:
        project: The project to draw on.
        x, y: Pixel coordinates.
        color: Color as hex string.

    Returns:
        True if the pixel was within bounds, False otherwise.
    """
    if not (0 <= x < project.width and 0 <= y < project.height):
        return False
    c = QColor(color)
    project.image.setPixelColor(x, y, c)
    project.is_dirty = True
    return True


def draw_rect(project: Project, x1: int, y1: int, x2: int, y2: int,
              color: str) -> None:
    """Draw a stroked rectangle outline.

    Args:
        project: The project to draw on.
        x1, y1: Start corner.
        x2, y2: End corner.
        color: Stroke color as hex string.
    """
    left, right = min(x1, x2), max(x1, x2)
    top, bottom = min(y1, y2), max(y1, y2)
    left = max(0, left); right = min(project.width - 1, right)
    top = max(0, top); bottom = min(project.height - 1, bottom)

    painter = QPainter(project.image)
    painter.setPen(QPen(QColor(color)))
    rect = QRect(left, top, right - left + 1, bottom - top + 1)
    painter.drawRect(rect)
    painter.end()
    project.is_dirty = True


def draw_ellipse(project: Project, x1: int, y1: int, x2: int, y2: int,
                 color: str) -> None:
    """Draw a stroked ellipse inscribed in the given rectangle.

    Args:
        project: The project to draw on.
        x1, y1: Start corner of bounding rect.
        x2, y2: End corner of bounding rect.
        color: Stroke color as hex string.
    """
    left, right = min(x1, x2), max(x1, x2)
    top, bottom = min(y1, y2), max(y1, y2)
    left = max(0, left); right = min(project.width - 1, right)
    top = max(0, top); bottom = min(project.height - 1, bottom)

    painter = QPainter(project.image)
    painter.setPen(QPen(QColor(color)))
    rect = QRect(left, top, right - left + 1, bottom - top + 1)
    painter.drawEllipse(rect)
    painter.end()
    project.is_dirty = True


def draw_line(project: Project, x1: int, y1: int, x2: int, y2: int,
              color: str) -> None:
    """Draw a line between two points using Bresenham's algorithm.

    Args:
        project: The project to draw on.
        x1, y1: Start point.
        x2, y2: End point.
        color: Line color as hex string.
    """
    c = QColor(color)
    dx = abs(x2 - x1)
    dy = abs(y2 - y1)
    sx = 1 if x1 < x2 else -1
    sy = 1 if y1 < y2 else -1
    err = dx - dy

    while True:
        if 0 <= x1 < project.width and 0 <= y1 < project.height:
            project.image.setPixelColor(x1, y1, c)
        if x1 == x2 and y1 == y2:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x1 += sx
        if e2 < dx:
            err += dx
            y1 += sy

    project.is_dirty = True


def flood_fill(project: Project, start_x: int, start_y: int,
               color: str) -> int:
    """Flood fill an area with a color.

    Args:
        project: The project to fill.
        start_x, start_y: Fill start point.
        color: Fill color as hex string.

    Returns:
        Number of pixels filled.
    """
    if not (0 <= start_x < project.width and 0 <= start_y < project.height):
        return 0

    target_rgba = project.image.pixel(start_x, start_y)
    new_rgba = QColor(color).rgba()
    if target_rgba == new_rgba:
        return 0

    count = 0
    stack = [(start_x, start_y)]
    w, h = project.width, project.height

    while stack:
        x, y = stack.pop()
        if 0 <= x < w and 0 <= y < h and project.image.pixel(x, y) == target_rgba:
            project.image.setPixel(x, y, new_rgba)
            count += 1
            stack.extend([(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)])

    if count > 0:
        project.is_dirty = True
    return count


def shift_image(project: Project, direction: str, bg_color: str) -> None:
    """Shift the entire image by 1 pixel in a direction.

    Args:
        project: The project to shift.
        direction: One of "left", "right", "up", "down".
        bg_color: Color for the newly exposed edge.
    """
    offsets = {"right": (1, 0), "left": (-1, 0), "down": (0, 1), "up": (0, -1)}
    dx, dy = offsets.get(direction, (0, 0))
    if dx == 0 and dy == 0:
        return

    temp = QImage(project.image.size(), QImage.Format.Format_ARGB32)
    temp.fill(QColor(bg_color))
    painter = QPainter(temp)
    painter.drawImage(QPoint(dx, dy), project.image)
    painter.end()

    project.image = temp
    project.is_dirty = True


def get_pixel(project: Project, x: int, y: int) -> str:
    """Get the color of a pixel as a hex string.

    Args:
        project: The project to query.
        x, y: Pixel coordinates.

    Returns:
        Hex color string (e.g. "#FF0000").
    """
    if not (0 <= x < project.width and 0 <= y < project.height):
        raise ValueError(f"Pixel ({x}, {y}) is out of bounds")
    return project.image.pixelColor(x, y).name()
