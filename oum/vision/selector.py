"""
Segment Selector
================
Builds fixed movie segments, extracts representative frames, scores them
with OpenCV heuristics, and selects the strongest hero moments.
"""

from __future__ import annotations

import base64
import json
import math
import subprocess
from dataclasses import dataclass, asdict
from pathlib import Path

from oum.utils.helpers import check_ffmpeg_installed, get_logger
from oum.vision.scorer import FrameScore, score_frame_details

try:
    from google import genai
    from google.genai import types
except ImportError:  # pragma: no cover - only used for optional fallback
    genai = None


INTRO_SKIP_SECONDS = 20.0


@dataclass
class Segment:
    """A fixed slice of the movie timeline."""

    index: int
    start_time: float
    end_time: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SegmentSelection:
    """Selection payload for a single segment."""

    index: int
    start_time: float
    end_time: float
    frame_paths: list[str]
    selected_frame_path: str
    selected_frame_score: float
    frame_scores: list[dict]
    frame_context: str
    ranking_score: float

    def to_dict(self) -> dict:
        return asdict(self)


def _get_video_duration(movie_path: str | Path) -> float:
    """Get video duration using ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(movie_path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    return float(result.stdout.strip())


def build_fixed_segments(
    movie_path: str | Path,
    segment_min_seconds: float = 14.5,
    segment_max_seconds: float = 16.0,
    usable_segments: list[dict] | None = None,
    intro_skip_seconds: float = INTRO_SKIP_SECONDS,
) -> list[Segment]:
    """
    Split a movie into fixed segments without scene detection.
    """
    if usable_segments:
        segments: list[Segment] = []
        index = 0
        target_seconds = (segment_min_seconds + segment_max_seconds) / 2.0
        for window in sorted(usable_segments, key=lambda item: item["start"]):
            start = max(float(window.get("start", 0.0)), intro_skip_seconds)
            end = float(window.get("end", start))
            if end - start < 4.0:
                continue

            window_len = end - start
            chunk_count = max(1, int(math.ceil(window_len / max(target_seconds, 1.0))))
            chunk_len = window_len / chunk_count

            for chunk_idx in range(chunk_count):
                chunk_start = start + (chunk_idx * chunk_len)
                chunk_end = end if chunk_idx == chunk_count - 1 else (chunk_start + chunk_len)
                if chunk_end - chunk_start < 4.0:
                    continue
                segments.append(
                    Segment(
                        index=index,
                        start_time=round(chunk_start, 3),
                        end_time=round(chunk_end, 3),
                    )
                )
                index += 1

        if segments:
            return segments

    duration = _get_video_duration(movie_path)
    if duration <= 0:
        raise ValueError(f"Video duration is invalid for {movie_path}: {duration}")

    # Choose a count that keeps each segment inside the target bounds.
    segment_count = max(1, math.ceil(duration / segment_max_seconds))
    segment_length = duration / segment_count
    while segment_length < segment_min_seconds and segment_count > 1:
        segment_count -= 1
        segment_length = duration / segment_count

    segment_length = max(segment_min_seconds, min(segment_max_seconds, segment_length))

    segments: list[Segment] = []
    start_time = intro_skip_seconds
    if duration <= intro_skip_seconds:
        start_time = 0.0
    for index in range(segment_count):
        end_time = duration if index == segment_count - 1 else min(duration, start_time + segment_length)
        if start_time < intro_skip_seconds:
            start_time = intro_skip_seconds
            if end_time <= start_time:
                continue
        segments.append(
            Segment(
                index=index,
                start_time=round(start_time, 3),
                end_time=round(end_time, 3),
            )
        )
        start_time = end_time

    return segments


def _extract_single_frame(movie_path: str | Path, timestamp: float, output_path: str | Path) -> None:
    """Extract a single movie frame with ffmpeg."""
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-ss",
            f"{timestamp:.3f}",
            "-i",
            str(movie_path),
            "-vframes",
            "1",
            "-q:v",
            "2",
            str(output_path),
        ],
        capture_output=True,
        text=True,
        timeout=45,
        check=True,
    )


def extract_segment_frames(
    movie_path: str | Path,
    segment: Segment,
    output_dir: str | Path,
) -> list[str]:
    """
    Extract two frames for a segment at 30% and 70% of its duration.
    """
    if not check_ffmpeg_installed():
        raise RuntimeError("ffmpeg/ffprobe not found. Install with: brew install ffmpeg")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    duration = max(segment.end_time - segment.start_time, 0.001)
    timestamps = [
        segment.start_time + (duration * 0.30),
        segment.start_time + (duration * 0.70),
    ]

    frame_paths: list[str] = []
    for idx, timestamp in enumerate(timestamps, start=1):
        output_path = output_dir / f"segment_{segment.index + 1:03d}_frame_{idx}.jpg"
        _extract_single_frame(movie_path, timestamp, output_path)
        frame_paths.append(str(output_path))

    return frame_paths


def _describe_frame_context(best_score: FrameScore) -> str:
    """Build a compact, script-friendly description of the selected frame."""
    strengths: list[str] = []
    if best_score.face_size >= 0.6:
        strengths.append("the child fills the frame confidently")
    if best_score.face_center >= 0.6:
        strengths.append("the child is centered like the hero")
    if best_score.sharpness >= 0.6:
        strengths.append("the shot is crisp and cinematic")
    if best_score.brightness >= 0.5:
        strengths.append("the lighting feels bright and readable")
    if best_score.motion >= 0.6:
        strengths.append("there is a sense of motion and momentum")
    if not strengths:
        strengths.append("the child reads clearly against the movie world")
    return ", ".join(strengths)


def evaluate_segment(
    movie_path: str | Path,
    segment: Segment,
    frames_output_dir: str | Path,
) -> SegmentSelection:
    """
    Extract, score, and summarize a single segment.
    """
    logger = get_logger("oum_pipeline.segment_selector")
    frame_paths = extract_segment_frames(movie_path, segment, frames_output_dir)

    frame_scores = [
        score_frame_details(frame_paths[0], previous_image_path=frame_paths[1]),
        score_frame_details(frame_paths[1], previous_image_path=frame_paths[0]),
    ]
    best_score = max(frame_scores, key=lambda item: item.total)

    logger.info(
        "Segment %d %.2fs-%.2fs best frame %.4f",
        segment.index + 1,
        segment.start_time,
        segment.end_time,
        best_score.total,
    )

    return SegmentSelection(
        index=segment.index,
        start_time=segment.start_time,
        end_time=segment.end_time,
        frame_paths=frame_paths,
        selected_frame_path=best_score.image_path,
        selected_frame_score=best_score.total,
        frame_scores=[item.to_dict() for item in frame_scores],
        frame_context=_describe_frame_context(best_score),
        ranking_score=best_score.total,
    )


def _simulate_segment_score(segment: Segment, total_segments: int) -> float:
    """Deterministic pseudo-score for dry-run planning."""
    center_bias = 1 - abs((segment.index + 0.5) - (total_segments / 2)) / max(total_segments / 2, 1)
    rhythm_bias = 1 - ((segment.index % 3) * 0.08)
    return round(max(0.1, min(0.99, 0.55 + (center_bias * 0.25) + (rhythm_bias * 0.2))), 4)


def simulate_segment_selection(segments: list[Segment]) -> list[SegmentSelection]:
    """
    Build synthetic segment scores without extracting frames.
    """
    selections: list[SegmentSelection] = []
    total_segments = len(segments)
    for segment in segments:
        score = _simulate_segment_score(segment, total_segments)
        selections.append(
            SegmentSelection(
                index=segment.index,
                start_time=segment.start_time,
                end_time=segment.end_time,
                frame_paths=[],
                selected_frame_path="",
                selected_frame_score=score,
                frame_scores=[],
                frame_context="simulated hero frame context for dry run planning",
                ranking_score=score,
            )
        )
    return selections


def _encode_image_to_base64(image_path: str | Path) -> str:
    with open(image_path, "rb") as handle:
        return base64.b64encode(handle.read()).decode("utf-8")


def rank_frames_with_gpt_fallback(frame_paths: list[str], movie_name: str) -> list[str]:
    """
    Optional fallback: use one GPT Vision call to rank up to five frames.
    """
    if not frame_paths or genai is None:
        return frame_paths

    api_key = __import__("os").environ.get("GEMINI_API_KEY")
    if not api_key:
        return frame_paths

    client = genai.Client(api_key=api_key)

    prompt = (
        f"Rank these frames from the movie '{movie_name}' by hero quality for a child-centered reel. "
        "Prefer clear, bright, centered, emotionally strong frames. "
        "Return ONLY JSON like {\"ranking\": [2,1,3,4,5]} using the 1-based order of the images shown."
    )

    contents = [prompt]
    for frame_path in frame_paths[:5]:
        with open(frame_path, "rb") as f:
            image_bytes = f.read()
        contents.append(
            types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg")
        )

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=contents,
        config=types.GenerateContentConfig(
            temperature=0.2,
            max_output_tokens=200,
            response_mime_type="application/json",
        ),
    )

    content = response.text if response and response.text else ""
    parsed = json.loads(content or "{}")
    ranking = parsed.get("ranking", [])
    ranked_paths: list[str] = []
    for item in ranking:
        try:
            ranked_paths.append(frame_paths[int(item) - 1])
        except (ValueError, IndexError, TypeError):
            continue
    ranked_paths.extend([path for path in frame_paths if path not in ranked_paths])
    return ranked_paths


def fallback_select_segments_with_gpt(
    movie_path: str | Path,
    segments: list[Segment],
    frames_output_dir: str | Path,
    movie_name: str,
    top_n: int,
) -> list[SegmentSelection]:
    """
    Fallback path when OpenCV scoring is unavailable or fails broadly.

    Extracts one representative frame per segment, sends up to five frames to
    GPT Vision for ranking, and converts the ranking into segment selections.
    """
    logger = get_logger("oum_pipeline.segment_selector")
    candidates: list[SegmentSelection] = []

    for segment in segments[: max(top_n, 5)]:
        frame_paths = extract_segment_frames(movie_path, segment, frames_output_dir)
        representative_path = frame_paths[0] if frame_paths else ""
        candidates.append(
            SegmentSelection(
                index=segment.index,
                start_time=segment.start_time,
                end_time=segment.end_time,
                frame_paths=frame_paths,
                selected_frame_path=representative_path,
                selected_frame_score=0.0,
                frame_scores=[],
                frame_context="fallback hero-frame ranking from GPT Vision",
                ranking_score=0.0,
            )
        )

    ranked_paths = rank_frames_with_gpt_fallback(
        [candidate.selected_frame_path for candidate in candidates if candidate.selected_frame_path],
        movie_name=movie_name,
    )
    ranking_map = {path: len(ranked_paths) - idx for idx, path in enumerate(ranked_paths)}

    fallback_results: list[SegmentSelection] = []
    for candidate in candidates:
        ranking_score = float(ranking_map.get(candidate.selected_frame_path, 0))
        fallback_results.append(
            SegmentSelection(
                index=candidate.index,
                start_time=candidate.start_time,
                end_time=candidate.end_time,
                frame_paths=candidate.frame_paths,
                selected_frame_path=candidate.selected_frame_path,
                selected_frame_score=ranking_score,
                frame_scores=[],
                frame_context=candidate.frame_context,
                ranking_score=ranking_score,
            )
        )

    logger.warning("Using GPT Vision fallback to rank %d candidate frames", len(ranked_paths))
    return fallback_results


def select_top_segments(
    selections: list[SegmentSelection],
    top_n: int,
    min_gap_seconds: float = 6.0,
    transition_start: float | None = None,
    transition_end: float | None = None,
    boring_credits: list[dict] | None = None,
    intro_skip_seconds: float = INTRO_SKIP_SECONDS,
    manual_transition_start: float | None = None,
) -> list[SegmentSelection]:
    """
    Select the top-scoring non-adjacent segments.
    """
    if manual_transition_start is not None:
        transition_start = float(manual_transition_start)
        transition_end = transition_start + 4.0
    else:
        transition_start = float(transition_start) if transition_start is not None else intro_skip_seconds + 8.0
        transition_end = float(transition_end) if transition_end is not None else transition_start + 4.0
    boring_credits = boring_credits or []

    ranked = sorted(selections, key=lambda item: item.ranking_score, reverse=True)
    intro_zone = [item for item in ranked if item.end_time <= transition_start and item.start_time >= intro_skip_seconds]
    movie_zone = [item for item in ranked if item.start_time >= transition_end]

    intro_target = max(1, top_n // 2)
    movie_target = max(1, top_n - intro_target)

    chosen_intro = _pick_zone_segments(
        intro_zone,
        target=intro_target,
        min_gap_seconds=min_gap_seconds,
        boring_credits=boring_credits,
    )
    chosen_movie = _pick_zone_segments(
        movie_zone,
        target=movie_target,
        min_gap_seconds=min_gap_seconds,
        boring_credits=boring_credits,
    )

    chosen = sorted(chosen_intro + chosen_movie, key=lambda item: item.start_time)

    if len(chosen) < top_n:
        fallback = _build_evenly_spaced_fallback_segments(
            source=movie_zone if movie_zone else ranked,
            count=top_n - len(chosen),
            transition_end=transition_end,
            intro_skip_seconds=intro_skip_seconds,
        )
        chosen.extend(fallback)

    return sorted(chosen[:top_n], key=lambda item: item.start_time)


def _segment_inside_boring_credit(selection: SegmentSelection, boring_credits: list[dict]) -> bool:
    mid = (selection.start_time + selection.end_time) / 2.0
    for credit in boring_credits:
        if float(credit.get("start", -1.0)) <= mid <= float(credit.get("end", -1.0)):
            return True
    return False


def _pick_zone_segments(
    zone: list[SegmentSelection],
    target: int,
    min_gap_seconds: float,
    boring_credits: list[dict],
) -> list[SegmentSelection]:
    chosen: list[SegmentSelection] = []
    for candidate in zone:
        if _segment_inside_boring_credit(candidate, boring_credits):
            continue
        if not _passes_quality_filters(candidate):
            continue

        conflicts = False
        for existing in chosen:
            gap = max(existing.start_time, candidate.start_time) - min(existing.end_time, candidate.end_time)
            if gap < min_gap_seconds:
                conflicts = True
                break
        if conflicts:
            continue

        chosen.append(candidate)
        if len(chosen) >= target:
            break

    return chosen


def _build_evenly_spaced_fallback_segments(
    source: list[SegmentSelection],
    count: int,
    transition_end: float,
    intro_skip_seconds: float,
) -> list[SegmentSelection]:
    if count <= 0:
        return []

    eligible = [s for s in source if s.start_time >= max(transition_end, intro_skip_seconds)]
    if not eligible:
        return []

    if len(eligible) <= count:
        return eligible

    picks: list[SegmentSelection] = []
    positions = [round(i * (len(eligible) - 1) / max(count - 1, 1)) for i in range(count)]
    for pos in positions:
        picks.append(eligible[int(pos)])
    return picks


def _passes_quality_filters(selection: SegmentSelection) -> bool:
    """Reject low-signal segments before final selection."""
    if not selection.frame_scores:
        return True

    best = max(selection.frame_scores, key=lambda item: float(item.get("total", 0.0)))
    face_signal = max(float(best.get("face_size", 0.0)), float(best.get("face_center", 0.0)))
    brightness = float(best.get("brightness", 0.0))
    motion = float(best.get("motion", 0.0))

    if face_signal < 0.18:
        return False
    if motion < 0.12:
        return False
    if brightness < 0.18:
        return False
    return True


def rerank_top_segments_with_gemini(
    selections: list[SegmentSelection],
    movie_name: str,
    top_n: int,
) -> list[SegmentSelection]:
    """
    Use Gemini only to rank the final top segment candidates.

    This never performs raw frame scanning; it only reorders candidate
    segment representative frames already extracted by the selector.
    """
    if not selections or genai is None:
        return sorted(selections, key=lambda item: (-item.ranking_score, item.start_time))[:top_n]

    api_key = __import__("os").environ.get("GEMINI_API_KEY")
    if not api_key:
        return sorted(selections, key=lambda item: (-item.ranking_score, item.start_time))[:top_n]

    candidates = sorted(selections, key=lambda item: (-item.ranking_score, item.start_time))[: max(top_n, 5)]
    frame_paths = [item.selected_frame_path for item in candidates if item.selected_frame_path]
    if len(frame_paths) < 2:
        return candidates[:top_n]

    client = genai.Client(api_key=api_key)
    prompt = (
        f"Rank these segment frames from '{movie_name}' for a cinematic reel. "
        "Prefer meaningful scenes with visible faces, good motion, and readable brightness. "
        "Return only JSON: {\"ranking\": [2,1,3,...]} using 1-based frame order."
    )
    contents = [prompt]
    for frame_path in frame_paths:
        with open(frame_path, "rb") as handle:
            contents.append(types.Part.from_bytes(data=handle.read(), mime_type="image/jpeg"))

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents,
            config=types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=160,
                response_mime_type="application/json",
            ),
        )
        payload = json.loads((response.text or "{}").strip() or "{}")
        ranking = payload.get("ranking", [])

        reranked: list[SegmentSelection] = []
        for entry in ranking:
            try:
                index = int(entry) - 1
            except (TypeError, ValueError):
                continue
            if 0 <= index < len(candidates):
                candidate = candidates[index]
                if candidate not in reranked:
                    reranked.append(candidate)

        for candidate in candidates:
            if candidate not in reranked:
                reranked.append(candidate)

        return reranked[:top_n]
    except Exception:
        return candidates[:top_n]
