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


def check(name: str, value: float, threshold: float, failed: bool) -> dict:
    """One check as it is stored: the number, the limit and the result."""
    return {"name": name, "value": value, "threshold": threshold, "passed": not failed}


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
    limits = {
        "too_small": (min(height, width), MIN_SIDE),
        "too_blurry": (measured["sharpness"], MIN_SHARPNESS),
        "too_dark": (measured["brightness"], MIN_BRIGHTNESS),
        "too_bright": (measured["brightness"], MAX_BRIGHTNESS),
        "glare": (measured["glare"], MAX_GLARE),
    }
    return measured | {
        "checks": [check(name, *limits[name], failed[name]) for name in failed],
        "reasons": [name for name, bad in failed.items() if bad],
    }


def picture_hash(image: np.ndarray) -> str:
    """A 64-bit fingerprint of what the picture looks like (difference hash)."""
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    tiny = cv2.resize(grey, (9, 8), interpolation=cv2.INTER_AREA)
    bits = (tiny[:, 1:] > tiny[:, :-1]).flatten()
    return f"{int(''.join('1' if bit else '0' for bit in bits), 2):016x}"


def distance(first: str, second: str) -> int:
    """How many of the 64 bits differ between two fingerprints."""
    return (int(first, 16) ^ int(second, 16)).bit_count()


def looks_like(first: str, second: str) -> bool:
    return distance(first, second) <= MAX_HASH_DISTANCE


# Paper is mostly white, so the photo rules for brightness and glare do not fit it.
MIN_DOCUMENT_SHARPNESS = 40.0
MIN_PAGE_SPREAD = 2.0  # standard deviation of grey levels; a blank page is flat

DOCUMENT_MESSAGES = {
    "too_small": "This page is too small to read. Scan or photograph it at full size.",
    "too_blurry": "This page is too blurry to read. Hold still and take it again.",
    "too_dark": "This page is too dark. Add light and take it again.",
    "blank_page": "This page looks blank. Check that the right side was scanned.",
}


def measure_document_page(image: np.ndarray, has_text: bool = False) -> dict:
    """Check one page. `has_text` means a PDF text layer exists, so the page is sharp by design."""
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    height, width = grey.shape
    scale = min(1.0, 1000 / max(height, width))
    small = cv2.resize(grey, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    measured = {
        "width": width,
        "height": height,
        "sharpness": round(float(cv2.Laplacian(small, cv2.CV_64F).var()), 1),
        "brightness": round(float(grey.mean()), 1),
        "spread": round(float(grey.std()), 1),
    }
    blank = measured["spread"] < MIN_PAGE_SPREAD and not has_text
    failed = {
        "too_small": min(height, width) < MIN_SIDE,
        "too_blurry": not has_text
        and not blank
        and measured["sharpness"] < MIN_DOCUMENT_SHARPNESS,
        "too_dark": measured["brightness"] < MIN_BRIGHTNESS,
        "blank_page": blank,
    }
    limits = {
        "too_small": (min(height, width), MIN_SIDE),
        "too_blurry": (measured["sharpness"], MIN_DOCUMENT_SHARPNESS),
        "too_dark": (measured["brightness"], MIN_BRIGHTNESS),
        "blank_page": (measured["spread"], MIN_PAGE_SPREAD),
    }
    return measured | {
        "checks": [check(name, *limits[name], failed[name]) for name in failed],
        "reasons": [name for name, bad in failed.items() if bad],
    }
