from pathlib import Path

import numpy as np
import pyvips


def decode(source: str | Path | bytes, long_edge: int) -> tuple[np.ndarray, float]:
    """Load an image as RGB uint8, shrunk so its long edge is at most `long_edge`.

    Uses shrink-on-load (JPEG is decoded at reduced size) and applies EXIF rotation.
    Returns the pixels, shape (height, width, 3), and the factor that maps their
    coordinates back to the original image (original = decoded * scale).
    Bytes are decoded in memory, so selfies never touch disk.
    """
    if isinstance(source, bytes):
        image = pyvips.Image.thumbnail_buffer(source, long_edge, size="down")
        original = pyvips.Image.new_from_buffer(source, "")
    else:
        image = pyvips.Image.thumbnail(str(source), long_edge, size="down")
        original = pyvips.Image.new_from_file(str(source))  # header only; pixels stay unread

    if image.hasalpha():
        image = image.flatten(background=[255])
    image = image.colourspace("srgb").cast("uchar")
    # EXIF rotation never changes the long edge, so the unrotated header is enough here.
    scale = max(original.width, original.height) / max(image.width, image.height)
    return image.numpy(), scale
