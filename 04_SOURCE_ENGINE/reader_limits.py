"""Conservative, dependency-free limits for local source extraction."""
from __future__ import annotations

from pathlib import Path

DEFAULT_MAX_FILE_BYTES = 100 * 1024 * 1024
DEFAULT_MAX_PAGES = 500
DEFAULT_MAX_PIXELS = 25_000_000
DEFAULT_MAX_IMAGES_PER_PAGE = 20
MIN_DPI = 72
MAX_DPI = 300


def validate_reader_limits(dpi: int, max_pages: int, max_pixels: int, max_images_per_page: int) -> None:
    if not MIN_DPI <= dpi <= MAX_DPI:
        raise ValueError(f"DPI phải nằm trong khoảng {MIN_DPI}–{MAX_DPI}.")
    for name, value in (
        ("max_pages", max_pages),
        ("max_pixels", max_pixels),
        ("max_images_per_page", max_images_per_page),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} phải là số nguyên dương.")


def validate_source_file(path: Path, max_file_bytes: int) -> None:
    if isinstance(max_file_bytes, bool) or not isinstance(max_file_bytes, int) or max_file_bytes <= 0:
        raise ValueError("Giới hạn dung lượng tệp phải là số nguyên dương.")
    if not path.is_file():
        raise ValueError(f"Không tìm thấy tệp nguồn: {path}")
    size = path.stat().st_size
    if size > max_file_bytes:
        raise ValueError(
            f"Tệp nguồn quá lớn ({size} bytes); giới hạn hiện tại là {max_file_bytes} bytes."
        )


def validate_page_count(page_count: int, max_pages: int) -> None:
    if page_count > max_pages:
        raise ValueError(
            f"PDF có {page_count} trang; giới hạn hiện tại là {max_pages} trang."
        )


def raster_pixel_dimensions(width_points: float, height_points: float, dpi: int, max_pixels: int) -> tuple[int, int]:
    if width_points <= 0 or height_points <= 0:
        raise ValueError("Kích thước trang PDF không hợp lệ.")
    if not MIN_DPI <= dpi <= MAX_DPI:
        raise ValueError(f"DPI phải nằm trong khoảng {MIN_DPI}–{MAX_DPI}.")
    width_px = max(1, round(width_points * dpi / 72))
    height_px = max(1, round(height_points * dpi / 72))
    if width_px * height_px > max_pixels:
        raise ValueError(
            f"Trang cần render {width_px}×{height_px} pixel, vượt giới hạn {max_pixels} pixel."
        )
    return width_px, height_px


def validate_image_dimensions(width: int, height: int, max_pixels: int) -> None:
    if width <= 0 or height <= 0:
        raise ValueError("Kích thước ảnh không hợp lệ.")
    if width * height > max_pixels:
        raise ValueError(
            f"Ảnh có {width * height} pixel; giới hạn hiện tại là {max_pixels} pixel."
        )


def bounded_image_count(candidate_count: int, max_images_per_page: int) -> int:
    if candidate_count < 0 or max_images_per_page <= 0:
        raise ValueError("Số lượng ảnh hoặc giới hạn ảnh không hợp lệ.")
    return min(candidate_count, max_images_per_page)
