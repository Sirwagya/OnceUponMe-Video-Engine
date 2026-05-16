"""
Movie Cleaner
=============
Builds structure-aware metadata for movie-only reels before segment selection.

Responsibilities:
- Detect credit regions (intro/end/text-only dark stretches)
- Detect the transformation transition (dark/static -> colorful/moving + face)
- Produce usable content segments
- Build deterministic jump-cut windows from a consistent visual cluster
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np

from oum.utils.helpers import get_logger
from oum.vision.selector import _get_video_duration

try:
    from google import genai
    from google.genai import types
except ImportError:  # pragma: no cover - optional online validation path
    genai = None
    types = None


DARK_THRESHOLD = 55.0
TEXT_EDGE_THRESHOLD = 0.085
MOTION_LOW_THRESHOLD = 0.045
MOTION_SPIKE_THRESHOLD = 0.13
COLOR_DIFF_THRESHOLD = 32.0
SATURATION_JUMP_THRESHOLD = 18.0
MIN_CREDIT_DURATION_SECONDS = 2.0
INTRO_SKIP_SECONDS = 20.0
TRANSITION_DURATION = 4.0
MIN_CONTINUOUS_DETECTION_SECONDS = 0.5


@dataclass
class FrameSignals:
    timestamp: float
    brightness: float
    intensity_std: float
    edge_density: float
    face_count: int
    face_area_ratio: float
    motion: float
    color_diff: float
    saturation: float
    hist_signature: list[float]


@dataclass
class ClusterSummary:
    cluster_id: int
    start: float
    end: float
    frame_count: int
    face_consistent: bool
    mean_motion: float
    mean_brightness: float



def _detect_faces(gray: np.ndarray, detector: cv2.CascadeClassifier) -> list[tuple[int, int, int, int]]:
    faces = detector.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(40, 40),
    )
    if len(faces) == 0:
        return []
    normalized: list[tuple[int, int, int, int]] = []
    for face in faces:
        x, y, w, h = face
        normalized.append((int(x), int(y), int(w), int(h)))
    return normalized


def _merge_close_intervals(intervals: list[dict], max_gap: float = 0.75) -> list[dict]:
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda item: item["start"])
    merged = [ordered[0].copy()]
    for interval in ordered[1:]:
        last = merged[-1]
        if interval["start"] <= last["end"] + max_gap:
            last["end"] = max(last["end"], interval["end"])
        else:
            merged.append(interval.copy())
    return merged


def _subtract_intervals(base_start: float, base_end: float, blockers: list[dict]) -> list[dict]:
    if base_end <= base_start:
        return []
    cursor = base_start
    parts: list[dict] = []
    for blocker in sorted(blockers, key=lambda item: item["start"]):
        b_start = max(base_start, blocker["start"])
        b_end = min(base_end, blocker["end"])
        if b_end <= b_start:
            continue
        if b_start > cursor:
            parts.append({"start": round(cursor, 3), "end": round(b_start, 3)})
        cursor = max(cursor, b_end)
    if cursor < base_end:
        parts.append({"start": round(cursor, 3), "end": round(base_end, 3)})
    return [p for p in parts if p["end"] - p["start"] >= 1.2]


def _in_any_interval(timestamp: float, intervals: list[dict]) -> bool:
    return any(interval["start"] <= timestamp <= interval["end"] for interval in intervals)


def _sample_video_signals(
    movie_path: str,
    stride_frames: int = 12,
    intro_skip_seconds: float = INTRO_SKIP_SECONDS,
) -> tuple[list[FrameSignals], float, float]:
    cap = cv2.VideoCapture(movie_path)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {movie_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    cascade_root = Path(getattr(getattr(cv2, "data", None), "haarcascades", ""))
    detector = cv2.CascadeClassifier(str(cascade_root / "haarcascade_frontalface_default.xml"))

    start_frame = max(0, int(intro_skip_seconds * fps))
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

    frame_index = start_frame
    sampled: list[FrameSignals] = []
    prev_gray_sample: np.ndarray | None = None
    prev_small_bgr: np.ndarray | None = None

    while cap.isOpened():
        ok, frame = cap.read()
        if not ok:
            break

        if frame_index % stride_frames != 0:
            frame_index += 1
            continue

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        brightness = float(np.mean(gray))
        intensity_std = float(np.std(gray))
        edges = cv2.Canny(gray, 100, 200)
        edge_density = float(np.count_nonzero(edges)) / float(gray.shape[0] * gray.shape[1])

        faces = _detect_faces(gray, detector)
        frame_area = float(gray.shape[0] * gray.shape[1])
        face_area_ratio = 0.0
        if faces:
            largest = max(faces, key=lambda face: face[2] * face[3])
            face_area_ratio = float(largest[2] * largest[3]) / max(frame_area, 1.0)

        motion = 0.0
        if prev_gray_sample is not None:
            diff = cv2.absdiff(gray, prev_gray_sample)
            motion = float(np.mean(diff) / 255.0)

        small_bgr = cv2.resize(frame, (96, 96), interpolation=cv2.INTER_AREA)
        color_diff = 0.0
        if prev_small_bgr is not None:
            color_diff = float(np.mean(np.abs(small_bgr.astype(np.float32) - prev_small_bgr.astype(np.float32))))

        saturation = float(np.mean(hsv[:, :, 1]))

        hist = cv2.calcHist([hsv], [0, 1], None, [8, 8], [0, 256, 0, 256])
        hist = cv2.normalize(hist, hist).flatten()

        sampled.append(
            FrameSignals(
                timestamp=round(frame_index / fps, 3),
                brightness=brightness,
                intensity_std=intensity_std,
                edge_density=edge_density,
                face_count=len(faces),
                face_area_ratio=face_area_ratio,
                motion=motion,
                color_diff=color_diff,
                saturation=saturation,
                hist_signature=[round(float(v), 6) for v in hist.tolist()],
            )
        )

        prev_gray_sample = gray
        prev_small_bgr = small_bgr
        frame_index += 1

    cap.release()
    sample_step_seconds = stride_frames / fps
    return sampled, fps, sample_step_seconds


def _detect_boring_credit_segments(signals: list[FrameSignals], sample_step_seconds: float) -> list[dict]:
    credit_flags = [
        (
            s.brightness < DARK_THRESHOLD
            and s.edge_density > TEXT_EDGE_THRESHOLD
            and s.face_count == 0
            and s.motion < MOTION_LOW_THRESHOLD
        )
        for s in signals
    ]

    segments: list[dict] = []
    start_idx: int | None = None

    for idx, is_credit in enumerate(credit_flags):
        if is_credit and start_idx is None:
            start_idx = idx
        if (not is_credit) and start_idx is not None:
            duration = (idx - start_idx) * sample_step_seconds
            if duration >= MIN_CREDIT_DURATION_SECONDS:
                segments.append(
                    {
                        "start": round(signals[start_idx].timestamp, 3),
                        "end": round(signals[idx - 1].timestamp + sample_step_seconds, 3),
                    }
                )
            start_idx = None

    if start_idx is not None:
        duration = (len(signals) - start_idx) * sample_step_seconds
        if duration >= MIN_CREDIT_DURATION_SECONDS:
            segments.append(
                {
                    "start": round(signals[start_idx].timestamp, 3),
                    "end": round(signals[-1].timestamp + sample_step_seconds, 3),
                }
            )

    return _merge_close_intervals(segments)


def _detect_transition(
    signals: list[FrameSignals],
    duration: float,
    sample_step_seconds: float,
    intro_skip_seconds: float = INTRO_SKIP_SECONDS,
) -> dict:
    if len(signals) < 2:
        start = intro_skip_seconds + max(0.0, (duration - intro_skip_seconds) * 0.4)
        end = min(duration, start + TRANSITION_DURATION)
        return {
            "start": round(start, 3),
            "end": round(end, 3),
            "duration": round(max(0.0, end - start), 3),
            "confidence": 0.55,
            "detected_at": round(start, 3),
            "detection_method": "fallback_fixed_duration",
            "detected_via_black_face": False,
        }

    continuous_seconds = 0.0
    candidate_start: float | None = None
    confirmed_start: float | None = None

    for signal in signals:
        if signal.timestamp < intro_skip_seconds:
            continue

        is_black_background = signal.brightness < DARK_THRESHOLD
        is_uniform_dark = signal.intensity_std < 18.0
        face_present = signal.face_count > 0

        if is_black_background and is_uniform_dark and face_present:
            if candidate_start is None:
                candidate_start = signal.timestamp
            continuous_seconds += sample_step_seconds
            if continuous_seconds >= MIN_CONTINUOUS_DETECTION_SECONDS:
                confirmed_start = candidate_start
                break
        else:
            candidate_start = None
            continuous_seconds = 0.0

    if confirmed_start is not None:
        transition_start = max(intro_skip_seconds, confirmed_start)
        transition_end = min(duration, transition_start + TRANSITION_DURATION)
        return {
            "start": round(transition_start, 3),
            "end": round(transition_end, 3),
            "duration": round(max(0.0, transition_end - transition_start), 3),
            "confidence": 0.98,
            "detected_at": round(transition_start, 3),
            "detection_method": "black_face_fixed_duration",
            "detected_via_black_face": True,
        }

    fallback_start = intro_skip_seconds + max(0.0, (duration - intro_skip_seconds) * 0.4)
    transition_start = max(intro_skip_seconds, fallback_start)
    transition_end = min(duration, transition_start + TRANSITION_DURATION)
    return {
        "start": round(transition_start, 3),
        "end": round(transition_end, 3),
        "duration": round(max(0.0, transition_end - transition_start), 3),
        "confidence": 0.55,
        "detected_at": round(transition_start, 3),
        "detection_method": "fallback_fixed_duration",
        "detected_via_black_face": False,
    }


def _build_content_window(
    duration: float,
    credit_segments: list[dict],
    intro_skip_seconds: float = INTRO_SKIP_SECONDS,
) -> tuple[float, float]:
    content_start = intro_skip_seconds
    content_end = duration

    if credit_segments:
        first = credit_segments[0]
        if first["start"] <= intro_skip_seconds + 3.0:
            content_start = min(duration, max(first["end"], intro_skip_seconds))

        last = credit_segments[-1]
        if last["end"] >= duration - 3.0:
            content_end = max(content_start, last["start"])

    return round(content_start, 3), round(content_end, 3)


def _hist_similarity(sig_a: list[float], sig_b: list[float]) -> float:
    a = np.asarray(sig_a, dtype=np.float32)
    b = np.asarray(sig_b, dtype=np.float32)
    a_norm = float(np.linalg.norm(a))
    b_norm = float(np.linalg.norm(b))
    if a_norm == 0.0 or b_norm == 0.0:
        return 0.0
    return float(np.dot(a, b) / (a_norm * b_norm))


def _build_clusters(signals: list[FrameSignals], usable_segments: list[dict], transition_start: float, content_end: float | None = None) -> list[ClusterSummary]:
    eff_end = content_end if content_end is not None else float("inf")
    search_start = transition_start if transition_start < eff_end else 0.0

    after_transition = [
        s for s in signals
        if s.timestamp >= search_start and s.timestamp <= eff_end and _in_any_interval(s.timestamp, usable_segments)
    ]
    if not after_transition:
        return []

    clusters: list[list[FrameSignals]] = []
    current: list[FrameSignals] = [after_transition[0]]

    for signal in after_transition[1:]:
        prev = current[-1]
        hist_similarity = _hist_similarity(signal.hist_signature, prev.hist_signature)
        same_face_state = signal.face_count > 0 and prev.face_count > 0

        if hist_similarity > 0.85 and same_face_state:
            current.append(signal)
        else:
            clusters.append(current)
            current = [signal]

    if current:
        clusters.append(current)

    summaries: list[ClusterSummary] = []
    for cluster_id, cluster in enumerate(clusters):
        summaries.append(
            ClusterSummary(
                cluster_id=cluster_id,
                start=round(cluster[0].timestamp, 3),
                end=round(cluster[-1].timestamp, 3),
                frame_count=len(cluster),
                face_consistent=all((s.face_count > 0) == (cluster[0].face_count > 0) for s in cluster),
                mean_motion=round(float(np.mean([s.motion for s in cluster])), 4),
                mean_brightness=round(float(np.mean([s.brightness for s in cluster])), 3),
            )
        )

    return summaries


def _build_jump_cut_windows(
    usable_segments: list[dict],
    clusters: list[ClusterSummary],
    transition_end: float,
    duration: float,
    clip_count: int = 4,
    clip_duration: float = 2.0,
    content_end: float | None = None,
) -> list[dict]:
    eff_end = content_end if content_end is not None else duration
    
    post_transition = [
        seg for seg in usable_segments
        if seg["end"] - seg["start"] >= clip_duration and seg["end"] > transition_end and seg["end"] <= eff_end
    ]
    if not post_transition:
        post_transition = [
            seg for seg in usable_segments
            if seg["end"] - seg["start"] >= clip_duration and seg["end"] <= eff_end
        ]
    
    if not post_transition:
        return []

    cluster_candidates = [
        cluster for cluster in clusters
        if cluster.end > transition_end and cluster.end - cluster.start >= clip_duration and cluster.end <= eff_end
    ]
    if not cluster_candidates:
        cluster_candidates = [
            cluster for cluster in clusters
            if cluster.end - cluster.start >= clip_duration and cluster.end <= eff_end
        ]

    windows = []
    ordered_clusters = sorted(cluster_candidates, key=lambda item: item.start)
    for cluster in ordered_clusters:
        if len(windows) >= clip_count:
            break
        window_start = max(transition_end, cluster.start)
        window_end = min(duration, window_start + clip_duration)
        if window_end - window_start < clip_duration:
            continue
        windows.append(
            {
                "index": len(windows),
                "start": round(window_start, 3),
                "end": round(window_end, 3),
                "cluster_id": cluster.cluster_id,
            }
        )

    if len(windows) < clip_count:
        fallback = post_transition[0]
        fallback_start = max(transition_end, fallback["start"])
        fallback_end = max(fallback_start + clip_duration, fallback["end"])
        max_start = max(fallback_start, fallback_end - clip_duration)
        filler = np.linspace(fallback_start, max_start, num=clip_count - len(windows))
        for start in filler:
            start_f = float(start)
            windows.append(
                {
                    "index": len(windows),
                    "start": round(start_f, 3),
                    "end": round(min(duration, start_f + clip_duration), 3),
                    "cluster_id": -1,
                }
            )

    return windows


def _overlaps(a_start: float, a_end: float, b_start: float, b_end: float) -> bool:
    return max(a_start, b_start) < min(a_end, b_end)


def _split_credit_types(
    boring_credits: list[dict],
    transition_segment: dict,
) -> tuple[list[dict], list[dict]]:
    transition_credits: list[dict] = []
    kept_boring: list[dict] = []

    t_start = float(transition_segment["start"])
    t_end = float(transition_segment["end"])

    for segment in boring_credits:
        s_start = float(segment["start"])
        s_end = float(segment["end"])
        if _overlaps(s_start, s_end, t_start, t_end):
            transition_credits.append(
                {
                    "start": round(max(s_start, t_start), 3),
                    "end": round(min(s_end, t_end), 3),
                    "credit_type": "transition_credit",
                }
            )
            if s_start < t_start:
                kept_boring.append({"start": round(s_start, 3), "end": round(t_start, 3), "credit_type": "boring_credit"})
            if s_end > t_end:
                kept_boring.append({"start": round(t_end, 3), "end": round(s_end, 3), "credit_type": "boring_credit"})
        else:
            kept_boring.append({"start": round(s_start, 3), "end": round(s_end, 3), "credit_type": "boring_credit"})

    return _merge_close_intervals(kept_boring), _merge_close_intervals(transition_credits)


def _extract_transition_validation_frames(movie_path: str, transition_segment: dict, temp_dir: Path) -> list[Path]:
    temp_dir.mkdir(parents=True, exist_ok=True)
    start = transition_segment["start"]
    end = transition_segment["end"]
    middle = (start + end) / 2.0
    timestamps = [max(0.0, start - 0.5), middle, min(end + 0.4, end + 1.2)]

    frames: list[Path] = []
    cap = cv2.VideoCapture(movie_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    for idx, ts in enumerate(timestamps):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(ts * fps))
        ok, frame = cap.read()
        if not ok:
            continue
        frame_path = temp_dir / f"transition_check_{idx}.jpg"
        cv2.imwrite(str(frame_path), frame)
        frames.append(frame_path)
    cap.release()
    return frames


def _validate_transition_with_gemini(movie_path: str, transition_segment: dict, output_dir: Path) -> dict:
    api_key = __import__("os").environ.get("GEMINI_API_KEY")
    if not api_key or genai is None or types is None:
        return {"enabled": False, "valid": True, "reason": "gemini_not_available"}

    client = genai.Client(api_key=api_key)
    frames = _extract_transition_validation_frames(movie_path, transition_segment, output_dir / "transition_validation_frames")
    if len(frames) < 2:
        return {"enabled": True, "valid": True, "reason": "insufficient_frames_for_validation"}

    prompt = (
        "You are validating a movie transition. Determine if these frames depict a real transformation moment: "
        "dark/static to colorful/moving with a face appearing or becoming prominent. "
        "Return JSON only: {\"valid\": true|false, \"confidence\": 0-1, \"reason\": \"...\"}."
    )

    contents: list[object] = [prompt]
    for frame_path in frames:
        contents.append(types.Part.from_bytes(data=frame_path.read_bytes(), mime_type="image/jpeg"))

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents,
            config=types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=180,
                response_mime_type="application/json",
            ),
        )
        payload = json.loads((response.text or "{}").strip() or "{}")
        return {
            "enabled": True,
            "valid": bool(payload.get("valid", True)),
            "confidence": float(payload.get("confidence", 0.5)),
            "reason": str(payload.get("reason", ""))[:240],
        }
    except Exception as exc:
        return {"enabled": True, "valid": True, "reason": f"gemini_validation_error:{exc}"}


def clean_movie_data(
    movie_path: str,
    output_path: str | Path | None = None,
    sample_stride_frames: int = 12,
    manual_transition_start: float | None = None,
    intro_skip_seconds: float = 23.0,
    content_end: float | None = None,
) -> dict:
    """
    Analyze movie structure and return cleaned segmentation metadata.

    This stage must run before segment selection.
    """
    logger = get_logger("oum_pipeline.movie_cleaner")

    duration = _get_video_duration(movie_path)
    signals, _, sample_step_seconds = _sample_video_signals(
        movie_path,
        stride_frames=sample_stride_frames,
        intro_skip_seconds=intro_skip_seconds,
    )
    if not signals:
        raise RuntimeError("Movie cleaner could not extract frame signals")

    boring_credits_raw = _detect_boring_credit_segments(signals, sample_step_seconds)

    auto_transition_segment = _detect_transition(
        signals,
        duration,
        sample_step_seconds=sample_step_seconds,
        intro_skip_seconds=intro_skip_seconds,
    )

    if manual_transition_start is not None:
        if manual_transition_start < intro_skip_seconds:
            raise ValueError("Transition cannot be inside skipped intro region")
        if manual_transition_start > duration:
            raise ValueError("Transition start exceeds video length")
        manual_end = min(duration, manual_transition_start + TRANSITION_DURATION)
        transition_segment = {
            "start": round(float(manual_transition_start), 3),
            "end": round(float(manual_end), 3),
            "duration": round(max(0.0, float(manual_end) - float(manual_transition_start)), 3),
            "confidence": 1.0,
            "detected_at": round(float(manual_transition_start), 3),
            "detection_method": "manual_override",
            "method": "manual_override",
            "detected_via_black_face": False,
            "manual_override": True,
        }
        transition_diff_seconds = abs(float(manual_transition_start) - float(auto_transition_segment["start"]))
    else:
        transition_segment = auto_transition_segment
        transition_diff_seconds = None

    transition_interval = {"start": transition_segment["start"], "end": transition_segment["end"]}
    boring_credits, transition_credits = _split_credit_types(boring_credits_raw, transition_segment)

    content_start, _auto_content_end = _build_content_window(
        duration,
        boring_credits,
        intro_skip_seconds=intro_skip_seconds,
    )
    # Override content_end if provided
    content_end = content_end if content_end is not None else _auto_content_end

    usable_segments = _subtract_intervals(content_start, content_end, boring_credits)
    usable_segments = [
        segment for segment in usable_segments
        if segment["start"] >= intro_skip_seconds
    ]

    if not _in_any_interval((transition_segment["start"] + transition_segment["end"]) / 2.0, usable_segments):
        usable_segments.append(transition_interval)
        usable_segments = _merge_close_intervals(usable_segments, max_gap=0.4)

    clusters = _build_clusters(signals, usable_segments, transition_start=transition_segment["end"], content_end=content_end)
    jump_cut_windows = _build_jump_cut_windows(
        usable_segments=usable_segments,
        clusters=clusters,
        transition_end=transition_segment["end"],
        duration=duration,
        content_end=content_end,
    )

    gemini_validation = {"enabled": False, "valid": True, "reason": "skipped"}
    if output_path:
        gemini_validation = _validate_transition_with_gemini(movie_path, transition_segment, Path(output_path).parent)

    result = {
        "duration": round(duration, 3),
        "intro_skip_seconds": intro_skip_seconds,
        "intro_skipped": True,
        "sample_step_seconds": round(sample_step_seconds, 3),
        "content_start": content_start,
        "content_end": content_end,
        "credit_segments": boring_credits + transition_credits,
        "boring_credits": boring_credits,
        "transition_credits": transition_credits,
        "transition_segment": {
            "start": transition_segment["start"],
            "end": transition_segment["end"],
            "duration": transition_segment.get("duration", round(max(0.0, transition_segment["end"] - transition_segment["start"]), 3)),
            "method": transition_segment.get("detection_method", "fixed_duration"),
            "confidence": transition_segment["confidence"],
            "detection_method": transition_segment["detection_method"],
            "detected_via_black_face": bool(transition_segment.get("detected_via_black_face", False)),
            "manual_override": bool(transition_segment.get("manual_override", False)),
            "validated_by_gemini": gemini_validation,
        },
        "usable_segments": usable_segments,
        "clusters": [asdict(cluster) for cluster in clusters],
        "jump_cut_windows": jump_cut_windows,
        "credit_filtering_applied": True,
        "manual_transition_override": manual_transition_start,
        "manual_auto_start_difference_seconds": round(transition_diff_seconds, 3) if transition_diff_seconds is not None else None,
    }

    if output_path:
        out_path = Path(output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        logger.info("Wrote clean movie data: %s", out_path)

    logger.info(
        "Movie cleaner complete: intro_skip=%ss content=%.2f-%.2fs, boring_credits=%d, usable=%d, transition=%.2f-%.2fs",
        intro_skip_seconds,
        content_start,
        content_end,
        len(boring_credits),
        len(usable_segments),
        transition_segment["start"],
        transition_segment["end"],
    )
    return result
