"""Is this photo usable? Plain OpenCV measurements; no model decides it.

The thresholds are starting values. Tune them on your own test photos.
"""

import cv2
import numpy as np

MIN_SIDE = 480  # pixels on the shorter side
MIN_SHARPNESS = 100.0  # variance of the Laplacian
MIN_BRIGHTNESS = 50.0  # average grey level, 0 to 255
MAX_BRIGHTNESS = 205.0
MAX_GLARE = 0.10  # share of pure white pixels
MAX_HASH_DISTANCE = 4  # out of 64 bits

MESSAGES = {
    "too_small": "The photo is too small. Use the camera at full resolution.",
    "too_blurry": "The photo is too blurry. Hold still and retake it.",
    "too_dark": "The photo is too dark. Add light and retake it.",
    "too_bright": "The photo is too bright. Avoid direct light and retake it.",
    "glare": "There is glare on the photo. Change the angle and retake it.",
}


def measure_photo(image: np.ndarray) -> dict:
    """`image` is a colour image as OpenCV reads it."""
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    height, width = grey.shape
    # Judge sharpness at one size, so big and small photos compare fairly.
    scale = min(1.0, 1000 / max(height, width))
    small = cv2.resize(grey, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

    measured = {
        "width": width,
        "height": height,
        "sharpness": round(float(cv2.Laplacian(small, cv2.CV_64F).var()), 1),
        "brightness": round(float(grey.mean()), 1),
        "glare": round(float((grey >= 250).mean()), 3),
    }
    failed = {
        "too_small": min(height, width) < MIN_SIDE,
        "too_blurry": measured["sharpness"] < MIN_SHARPNESS,
        "too_dark": measured["brightness"] < MIN_BRIGHTNESS,
        "too_bright": measured["brightness"] > MAX_BRIGHTNESS,
        "glare": measured["glare"] > MAX_GLARE,
    }
    return measured | {"reasons": [name for name, bad in failed.items() if bad]}


def picture_hash(image: np.ndarray) -> str:
    """A 64-bit fingerprint of what the picture looks like (difference hash)."""
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    tiny = cv2.resize(grey, (9, 8), interpolation=cv2.INTER_AREA)
    bits = (tiny[:, 1:] > tiny[:, :-1]).flatten()
    return f"{int(''.join('1' if bit else '0' for bit in bits), 2):016x}"


def looks_like(first: str, second: str) -> bool:
    return (int(first, 16) ^ int(second, 16)).bit_count() <= MAX_HASH_DISTANCE
