"""Text locator using PaddleOCR to find text positions in screenshots."""

import os
from typing import Tuple

try:
    from paddleocr import PaddleOCR
except ImportError:
    PaddleOCR = None

# Global OCR instance (lazy-loaded)
_ocr_instance = None


def _get_ocr_instance():
    """Get or create a global PaddleOCR instance."""
    global _ocr_instance
    if _ocr_instance is None:
        if PaddleOCR is None:
            raise ImportError(
                "PaddleOCR is not installed. Please install it with: pip install paddleocr"
            )
        # Initialize PaddleOCR with minimal config to avoid version compatibility issues
        try:
            _ocr_instance = PaddleOCR(
                lang="ch",
                use_angle_cls=False,
                use_gpu=False,
                enable_mkldnn=False,
            )
        except Exception as e:
            # If initialization fails, try with even fewer parameters
            try:
                _ocr_instance = PaddleOCR(lang="ch")
            except Exception as e2:
                raise ImportError(
                    f"Failed to initialize PaddleOCR: {e2}. "
                    "You may need to reinstall: pip install --upgrade paddleocr paddlepaddle"
                )
    return _ocr_instance


def find_text_center(image_path: str, target: str) -> Tuple[int, int] | None:
    """
    Find the center point of a text string in an image using OCR.

    Args:
        image_path: Path to the screenshot image file.
        target: The text string to search for.

    Returns:
        Tuple of (x, y) center coordinates if found, None otherwise.
    """
    if not os.path.exists(image_path):
        return None

    try:
        ocr = _get_ocr_instance()
        result = ocr.ocr(image_path, cls=False)

        if not result or not result[0]:
            return None

        # Normalize target text (remove spaces, handle case)
        target_normalized = target.strip()

        # Search through all detected text
        for line in result[0]:
            if not line:
                continue

            # line format: [[[x1,y1],[x2,y2],[x3,y3],[x4,y4]], (text, score)]
            points, (text, score) = line
            text_normalized = text.strip()

            # Check for exact match or contains match
            if target_normalized == text_normalized or target_normalized in text_normalized:
                # Calculate center point from bounding box
                xs = [p[0] for p in points]
                ys = [p[1] for p in points]
                center_x = int(sum(xs) / len(xs))
                center_y = int(sum(ys) / len(ys))
                return (center_x, center_y)

        return None

    except Exception as e:
        # Silently fail and return None to allow fallback
        print(f"OCR error: {e}")
        return None

