"""
Transition Detector
====================
Detects transition boundaries within a movie segment for the movie-only pipeline.

The movie already contains:
    - intro portion (real child)
    - transition scene (child transformation)
    - continuation (stylized movie)

This module identifies those boundaries so ffmpeg can extract
each portion independently. No AI generation — just extraction.

Usage:
    from oum.vision.transition_detector import detect_transition_segment
    timestamps = detect_transition_segment(selected_segment)
"""

from __future__ import annotations

from oum.utils.helpers import get_logger


import cv2
from oum.vision.selector import _get_video_duration
from oum.vision.movie_cleaner import INTRO_SKIP_SECONDS


import numpy as np

TRANSITION_DURATION = 4.0
MIN_CONTINUOUS_DETECTION_SECONDS = 0.5


def _is_strict_frame(frame, detector) -> bool:
    """Implement exact strict frame validation."""
    # STEP 1: PREPROCESSING
    # Resize frame to smaller resolution for speed
    resized = cv2.resize(frame, (320, 180))
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

    # STEP 2: HARD REJECTION - BRIGHT PIXELS
    bright_ratio = (gray > 120).mean()
    if bright_ratio > 0.05:
        return False

    # STEP 3: DARK DOMINANCE (STRICT)
    dark_ratio = (gray < 50).mean()
    if dark_ratio < 0.85:
        return False

    # STEP 4: GLOBAL BRIGHTNESS
    if gray.mean() >= 50.0:
        return False

    # STEP 5: COLOR REJECTION
    b, g, r = cv2.split(resized)
    b = b.astype(np.int16)
    g = g.astype(np.int16)
    r = r.astype(np.int16)
    colorfulness = np.abs(r - g).mean() + np.abs(g - b).mean() + np.abs(b - r).mean()
    if colorfulness > 20.0:
        return False

    # STEP 6: EDGE SIMPLICITY
    edges = cv2.Canny(gray, 100, 200)
    edge_density = (edges > 0).mean()
    if edge_density >= 0.08:
        return False

    # STEP 7: FACE DETECTION
    faces = detector.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=4,
        minSize=(30, 30)  # slightly reduced since we resized to 320x180
    )
    return len(faces) > 0


def _detect_transition_start_black_face(movie_path: str, duration: float, stride_frames: int = 12) -> float | None:
    """Fast-forward scan for approximate transition start, precise backtrack, and 90% temporal validation."""
    cap = cv2.VideoCapture(movie_path)
    if not cap.isOpened():
        return None

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    start_frame = max(0, int(INTRO_SKIP_SECONDS * fps))
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

    cascade_root = cv2.data.haarcascades if hasattr(cv2, "data") else ""
    detector = cv2.CascadeClassifier(f"{cascade_root}haarcascade_frontalface_default.xml")

    frame_index = start_frame
    found_ts: float | None = None

    # Stage A: Fast-forward scan
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        ts = frame_index / fps
        if ts > duration:
            break

        if _is_strict_frame(frame, detector):
            found_ts = ts
            break

        # Fast-forward jump
        frame_index += stride_frames
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)

    if found_ts is None:
        cap.release()
        return None

    # Stage B: Precise Backtrack (frame by frame)
    curr_frame = frame_index
    precise_start_frame = curr_frame
    while curr_frame > start_frame:
        curr_frame -= 1
        cap.set(cv2.CAP_PROP_POS_FRAMES, curr_frame)
        ret, frame = cap.read()
        if not ret or not _is_strict_frame(frame, detector):
            precise_start_frame = curr_frame + 1
            break
        precise_start_frame = curr_frame

    # Stage C: Forward Validation (4 seconds check, 90% passing)
    cap.set(cv2.CAP_PROP_POS_FRAMES, precise_start_frame)
    required_frames = int(fps * TRANSITION_DURATION)
    max_check_frames = min(required_frames, int((duration * fps) - precise_start_frame))
    
    if max_check_frames <= 0:
        cap.release()
        return None

    valid_count = 0
    total_checked = 0

    for i in range(max_check_frames):
        ret, frame = cap.read()
        if not ret:
            break
            
        total_checked += 1
        if _is_strict_frame(frame, detector):
            valid_count += 1
            
    cap.release()
    
    if total_checked == 0:
        return None
        
    pass_ratio = valid_count / total_checked
    if pass_ratio < 0.90:
        return None

    return precise_start_frame / fps


def detect_transition_segment(
    selected_segment: dict,
    movie_path: str | None = None,
    clean_movie_data: dict | None = None,
    manual_start: float | None = None,
) -> dict:
    """Detect transition start and derive fixed 4s transition window."""
    logger = get_logger("oum_pipeline.transition_detector")

    duration = None
    if movie_path:
        duration = _get_video_duration(movie_path)
        if duration <= 0:
            raise ValueError(f"Invalid movie duration: {duration}")

    if manual_start is not None:
        if duration is None:
            if not movie_path:
                raise ValueError("movie_path is required for manual transition override")
            duration = _get_video_duration(movie_path)
        if manual_start < INTRO_SKIP_SECONDS:
            raise ValueError("Transition cannot be inside skipped intro region")
        if manual_start > duration:
            raise ValueError("Transition start exceeds video length")

        transition_start = float(manual_start)
        transition_end = min(duration, transition_start + TRANSITION_DURATION)
        intro_start = max(INTRO_SKIP_SECONDS, transition_start - 3.5)
        result = {
            "intro_start": round(intro_start, 3),
            "transition_start": round(transition_start, 3),
            "transition_end": round(transition_end, 3),
            "duration": round(max(0.0, transition_end - transition_start), 3),
            "confidence": 1.0,
            "method": "manual_override",
            "detection_method": "manual_override",
            "peak_time": round(transition_start, 3),
            "detected_via_black_face": False,
            "transition_detected": True,
        }
        logger.info("Transition manually overridden at %.2fs", transition_start)
        return result

    # PRIORITY 1: Fast Scan + Backtrack Fallback (STRICT)
    if movie_path and duration is not None:
        start_black_face = _detect_transition_start_black_face(movie_path, duration, stride_frames=12)
        if start_black_face is not None:
            transition_start = max(INTRO_SKIP_SECONDS, float(start_black_face))
            transition_end = min(duration, transition_start + TRANSITION_DURATION)
            intro_start = max(INTRO_SKIP_SECONDS, transition_start - 3.5)
            result = {
                "intro_start": round(intro_start, 3),
                "transition_start": round(transition_start, 3),
                "transition_end": round(transition_end, 3),
                "duration": round(max(0.0, transition_end - transition_start), 3),
                "confidence": 0.99,
                "method": "strict_black_face_fast_backtrack",
                "detection_method": "strict_black_face_fast_backtrack",
                "peak_time": round(transition_start, 3),
                "detected_via_black_face": True,
                "transition_detected": True,
            }
            logger.info("Transition detected via STRICT FAST+BACKTRACK at %.2fs", transition_start)
            return result

    # PRIORITY 2: Cleaner data (Stage 1 pre-calculated analysis) - as backup
    if clean_movie_data and clean_movie_data.get("transition_segment"):
        segment = clean_movie_data["transition_segment"]
        transition_start = max(float(segment.get("start", 0.0)), INTRO_SKIP_SECONDS)
        if duration is None and movie_path:
            duration = _get_video_duration(movie_path)
        transition_end = transition_start + TRANSITION_DURATION
        if duration is not None:
            transition_end = min(duration, transition_end)
        intro_start = max(INTRO_SKIP_SECONDS, transition_start - 3.5)
        return {
            "intro_start": round(intro_start, 3),
            "transition_start": round(transition_start, 3),
            "transition_end": round(transition_end, 3),
            "duration": round(max(0.0, transition_end - transition_start), 3),
            "method": "black_face_fixed_duration" if segment.get("detected_via_black_face") else "cleaner_fixed_duration",
            "detection_method": f"movie_cleaner:{segment.get('detection_method', 'unknown')}",
            "peak_time": round(transition_start, 3),
            "confidence": float(segment.get("confidence", 0.55)),
            "validation": segment.get("validated_by_gemini", {}),
            "detected_via_black_face": bool(segment.get("detected_via_black_face", False)),
            "transition_detected": True,
        }


    if duration is None:
        if not movie_path:
            raise ValueError("movie_path is required when cleaner transition is unavailable")
        duration = _get_video_duration(movie_path)

    transition_start = INTRO_SKIP_SECONDS + max(0.0, (duration - INTRO_SKIP_SECONDS) * 0.4)
    transition_end = min(duration, transition_start + TRANSITION_DURATION)
    intro_start = max(INTRO_SKIP_SECONDS, transition_start - 3.5)
    result = {
        "intro_start": round(intro_start, 3),
        "transition_start": round(transition_start, 3),
        "transition_end": round(transition_end, 3),
        "duration": round(max(0.0, transition_end - transition_start), 3),
        "confidence": 0.55,
        "method": "fallback_fixed_duration",
        "detection_method": "fallback_fixed_duration",
        "peak_time": round(transition_start, 3),
        "detected_via_black_face": False,
        "transition_detected": False,
    }

    logger.info(
        "Transition fallback start %.2fs with fixed %.2fs duration.",
        result["transition_start"],
        result["duration"],
    )

    return result
