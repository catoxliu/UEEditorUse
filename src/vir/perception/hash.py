"""64-bit perceptual hash for handle appearance keys."""

from __future__ import annotations

import cv2
import numpy as np


def phash64(crop: np.ndarray) -> str:
    """Return a 16-hex-character 64-bit DCT perceptual hash."""
    image = np.asarray(crop)
    if image.ndim == 3:
        gray = cv2.cvtColor(image.astype(np.uint8), cv2.COLOR_RGB2GRAY)
    else:
        gray = image.astype(np.float64)
    resized = cv2.resize(gray, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    dct = cv2.dct(resized)
    low = dct[:8, :8].copy()
    low[0, 0] = 0.0
    median = float(np.median(low))
    bits = (low > median).reshape(-1)
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    return f"{value:016x}"


def hash_distance(a: str, b: str) -> float:
    """Return normalized Hamming distance in [0, 1]."""
    left = int(a, 16)
    right = int(b, 16)
    return float((left ^ right).bit_count()) / 64.0
