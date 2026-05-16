"""
Scene Extractor
================
Extracts key frames from movie files using ffmpeg for analysis and reference.

Provides two extraction strategies:
  - uniform: evenly-spaced frames across the video
  - scene_change: frames at detected scene boundaries

The extracted frames serve dual purpose:
  1. Fed to GPT-4o Vision for movie analysis
  2. Used for segment scoring and transition detection

Usage:
    from oum.vision.extractor import extract_key_frames, detect_scene_changes
    frames = extract_key_frames("movie.mp4", "output/frames/")

Requirements:
    ffmpeg and ffprobe must be installed (brew install ffmpeg)
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

from oum.utils.helpers import check_ffmpeg_installed, get_logger


@dataclass
class ExtractedScene:
    """A single extracted frame from a movie file."""

    frame_path: str
    timestamp_seconds: float
    scene_index: int


def _get_video_duration(movie_path: str | Path) -> float:
    """Get video duration in seconds using ffprobe."""
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(movie_path),
        ],
        capture_output=True, text=True, timeout=30,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"ffprobe failed for {movie_path}: {result.stderr.strip()}"
        )
    return float(result.stdout.strip())


def _format_timestamp_label(seconds: float) -> str:
    """Format seconds into a filename-safe label like 01m30s."""
    m = int(seconds // 60)
    s = int(seconds % 60)
    return f"{m:02d}m{s:02d}s"


def extract_key_frames(
    movie_path: str | Path,
    output_dir: str | Path,
    num_frames: int = 20,
    strategy: str = "uniform",
) -> list[ExtractedScene]:
    """
    Extract key frames from a movie file using ffmpeg.

    Args:
        movie_path: Path to the movie video file.
        output_dir: Directory to save extracted frames.
        num_frames: Target number of frames to extract.
        strategy: Extraction strategy — "uniform" or "scene_change".

    Returns:
        List of ExtractedScene with paths and timestamps.

    Raises:
        RuntimeError: If ffmpeg is not installed or extraction fails.
    """
    if not check_ffmpeg_installed():
        raise RuntimeError(
            "ffmpeg/ffprobe not found. Install with: brew install ffmpeg"
        )

    logger = get_logger("oum_pipeline.scene_extractor")
    movie_path = Path(movie_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if strategy == "scene_change":
        return detect_scene_changes(movie_path, output_dir, max_frames=num_frames)

    # --- Uniform strategy ---
    duration = _get_video_duration(movie_path)
    logger.info("Movie duration: %.1fs, extracting %d frames", duration, num_frames)

    # Skip first/last 5% to avoid logos/credits
    start_time = duration * 0.05
    end_time = duration * 0.95
    usable_duration = end_time - start_time
    interval = usable_duration / num_frames

    scenes: list[ExtractedScene] = []
    for i in range(num_frames):
        timestamp = start_time + (i * interval) + (interval / 2)
        ts_label = _format_timestamp_label(timestamp)
        filename = f"frame_{i + 1:03d}_{ts_label}.jpg"
        output_path = output_dir / filename

        cmd = [
            "ffmpeg", "-y",
            "-ss", str(timestamp),
            "-i", str(movie_path),
            "-frames:v", "1",
            "-q:v", "2",
            str(output_path),
        ]

        try:
            subprocess.run(
                cmd, capture_output=True, text=True,
                timeout=30, check=True,
            )
        except subprocess.CalledProcessError as e:
            logger.warning("Frame extraction failed at %.1fs: %s", timestamp, e.stderr[:200])
            continue

        if output_path.exists() and output_path.stat().st_size > 1000:
            scenes.append(ExtractedScene(
                frame_path=str(output_path),
                timestamp_seconds=round(timestamp, 2),
                scene_index=i,
            ))
        else:
            logger.warning("Frame at %.1fs too small or missing, skipping", timestamp)

    logger.info("Extracted %d/%d frames successfully", len(scenes), num_frames)
    return scenes


def detect_scene_changes(
    movie_path: str | Path,
    output_dir: str | Path,
    threshold: float = 0.3,
    max_frames: int = 25,
) -> list[ExtractedScene]:
    """
    Extract frames at scene change boundaries using ffmpeg's scene filter.

    This produces more visually diverse frames than uniform sampling.

    Args:
        movie_path: Path to the movie video file.
        output_dir: Directory to save extracted frames.
        threshold: Scene change detection threshold (0.0–1.0, lower = more sensitive).
        max_frames: Maximum number of frames to extract.

    Returns:
        List of ExtractedScene with paths and timestamps.
    """
    if not check_ffmpeg_installed():
        raise RuntimeError(
            "ffmpeg/ffprobe not found. Install with: brew install ffmpeg"
        )

    logger = get_logger("oum_pipeline.scene_extractor")
    movie_path = Path(movie_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Use ffmpeg scene detection filter
    # -vf select='gt(scene,T)' detects frames where scene change exceeds threshold
    output_pattern = str(output_dir / "scene_%03d.jpg")

    cmd = [
        "ffmpeg", "-y",
        "-i", str(movie_path),
        "-vf", f"select='gt(scene,{threshold})',showinfo",
        "-vsync", "0",
        "-frames:v", str(max_frames),
        "-q:v", "2",
        output_pattern,
    ]

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True,
            timeout=120, check=True,
        )
    except subprocess.CalledProcessError as e:
        logger.warning(
            "Scene detection failed, falling back to uniform: %s",
            e.stderr[:200],
        )
        return extract_key_frames(movie_path, output_dir, num_frames=max_frames, strategy="uniform")

    # Parse timestamps from ffmpeg showinfo output
    import re
    timestamps: list[float] = []
    for line in result.stderr.split("\n"):
        match = re.search(r"pts_time:(\d+\.?\d*)", line)
        if match:
            timestamps.append(float(match.group(1)))

    # Collect extracted frames
    scenes: list[ExtractedScene] = []
    for i, frame_file in enumerate(sorted(output_dir.glob("scene_*.jpg"))):
        if frame_file.stat().st_size < 1000:
            continue
        ts = timestamps[i] if i < len(timestamps) else 0.0
        ts_label = _format_timestamp_label(ts)
        # Rename to include timestamp
        new_name = output_dir / f"frame_{i + 1:03d}_{ts_label}.jpg"
        frame_file.rename(new_name)

        scenes.append(ExtractedScene(
            frame_path=str(new_name),
            timestamp_seconds=round(ts, 2),
            scene_index=i,
        ))

    logger.info("Scene detection extracted %d frames", len(scenes))

    # If scene detection found too few frames, supplement with uniform
    if len(scenes) < 5:
        logger.warning("Too few scene changes detected, supplementing with uniform frames")
        uniform = extract_key_frames(
            movie_path, output_dir,
            num_frames=max(10, max_frames - len(scenes)),
            strategy="uniform",
        )
        # Merge and deduplicate by proximity (skip if within 5s of existing)
        existing_ts = {s.timestamp_seconds for s in scenes}
        for u in uniform:
            if not any(abs(u.timestamp_seconds - t) < 5.0 for t in existing_ts):
                scenes.append(u)
                existing_ts.add(u.timestamp_seconds)
        scenes.sort(key=lambda s: s.timestamp_seconds)

    return scenes[:max_frames]
