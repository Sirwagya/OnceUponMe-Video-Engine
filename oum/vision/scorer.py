"""
Frame Scorer
============
Scores extracted movie frames using deterministic OpenCV heuristics.

The scoring system is tuned for a simple question:
    "When does the child look most like a hero?"

It prioritizes a clear, prominent, centered face with enough detail and
light to work well in a short-form reel.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path

import numpy as np

from oum.utils.helpers import get_logger

try:
    import cv2
except ImportError as exc:  # pragma: no cover - import guard
    cv2 = None
    CV2_IMPORT_ERROR = exc
else:
    CV2_IMPORT_ERROR = None


@dataclass
class FrameScore:
    """Detailed breakdown for a frame score."""

    image_path: str
    face_size: float
    face_center: float
    sharpness: float
    brightness: float
    motion: float
    total: float

    def to_dict(self) -> dict:
        return asdict(self)


def _require_cv2() -> None:
    """Raise a helpful error if OpenCV is unavailable."""
    if cv2 is None:
        raise RuntimeError(
            "opencv-python-headless is required for movie reel frame scoring."
        ) from CV2_IMPORT_ERROR


def _load_image(image_path: str | Path) -> np.ndarray:
    """Load an image from disk."""
    _require_cv2()
    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f"Could not read image: {image_path}")
    return image


def _clamp01(value: float) -> float:
    """Clamp a value to the 0-1 range."""
    return max(0.0, min(1.0, float(value)))


def _detect_primary_face(image: np.ndarray) -> tuple[int, int, int, int] | None:
    """Detect the largest frontal face in the image."""
    _require_cv2()
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    detector = cv2.CascadeClassifier(str(cascade_path))
    faces = detector.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(40, 40),
    )
    if len(faces) == 0:
        return None
    return max(faces, key=lambda box: box[2] * box[3])


def _face_size_score(face: tuple[int, int, int, int] | None, width: int, height: int) -> float:
    """Score how prominent the detected face is in the frame."""
    if face is None:
        return 0.0
    _, _, face_w, face_h = face
    face_area_ratio = (face_w * face_h) / max(width * height, 1)
    return _clamp01(face_area_ratio / 0.12)


def _face_center_score(face: tuple[int, int, int, int] | None, width: int, height: int) -> float:
    """Score how close the face is to the visual center."""
    if face is None:
        return 0.0
    x, y, face_w, face_h = face
    face_center_x = x + (face_w / 2)
    face_center_y = y + (face_h / 2)
    image_center_x = width / 2
    image_center_y = height / 2
    distance = ((face_center_x - image_center_x) ** 2 + (face_center_y - image_center_y) ** 2) ** 0.5
    max_distance = ((image_center_x ** 2) + (image_center_y ** 2)) ** 0.5
    return _clamp01(1 - (distance / max(max_distance, 1)))


def _sharpness_score(image: np.ndarray) -> float:
    """Estimate sharpness using Laplacian variance."""
    _require_cv2()
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    variance = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    return _clamp01(variance / 750.0)


def _brightness_score(image: np.ndarray) -> float:
    """Estimate brightness using mean pixel intensity."""
    gray = image.mean(axis=2)
    mean_intensity = float(gray.mean())
    # Favor frames that are well lit without needing perfect white balance.
    return _clamp01((mean_intensity - 40.0) / 170.0)


def _motion_score(image: np.ndarray, previous_image: np.ndarray | None) -> float:
    """Estimate motion/energy against a neighboring frame when available."""
    if previous_image is None:
        return 0.5
    _require_cv2()
    current_gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    previous_gray = cv2.cvtColor(previous_image, cv2.COLOR_BGR2GRAY)
    diff = cv2.absdiff(current_gray, previous_gray)
    mean_diff = float(diff.mean())
    return _clamp01(mean_diff / 40.0)


def score_frame_details(
    image_path: str | Path,
    previous_image_path: str | Path | None = None,
) -> FrameScore:
    """
    Score a frame using deterministic visual heuristics.

    Args:
        image_path: Path to the frame image to score.
        previous_image_path: Optional neighboring frame for motion scoring.

    Returns:
        FrameScore with sub-scores and weighted total.
    """
    logger = get_logger("oum_pipeline.frame_scorer")
    image = _load_image(image_path)
    previous_image = _load_image(previous_image_path) if previous_image_path else None

    height, width = image.shape[:2]
    face = _detect_primary_face(image)

    face_size = _face_size_score(face, width, height)
    face_center = _face_center_score(face, width, height)
    sharpness = _sharpness_score(image)
    brightness = _brightness_score(image)
    motion = _motion_score(image, previous_image)

    total = (
        face_size * 0.35
        + face_center * 0.25
        + sharpness * 0.2
        + brightness * 0.1
        + motion * 0.1
    )

    result = FrameScore(
        image_path=str(image_path),
        face_size=round(face_size, 4),
        face_center=round(face_center, 4),
        sharpness=round(sharpness, 4),
        brightness=round(brightness, 4),
        motion=round(motion, 4),
        total=round(total, 4),
    )
    logger.debug("Frame score for %s: %s", image_path, result.to_dict())
    return result


def score_frame(image_path: str | Path) -> float:
    """
    Return the total weighted score for a single frame.

    This wrapper matches the requested core interface.
    """
    return score_frame_details(image_path).total
