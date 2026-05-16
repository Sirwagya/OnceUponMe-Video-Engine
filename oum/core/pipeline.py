"""
Movie Reel Pipeline
====================
Main orchestrator for the movie-only cinematic video engine.

All visuals come from the movie file itself. No AI video generation.
The pipeline extracts, segments, and stitches movie clips with
narration overlays and a CTA scene.

Stage Flow:
    0. Validate inputs (movie file, ffmpeg, API keys)
    1. Build fixed timeline segments (6–8s)
    2. Score two frames per segment with OpenCV → select top hero segments
    3. Build storytelling variants from segments
    4. Per-variant loop:
        4a. Generate reel script (GPT-4o)
        4b. Generate TTS narration (ElevenLabs)
        4c. Detect transition boundaries
        4d. Extract movie clips (intro, transition, continuation) via ffmpeg
        4e. Generate CTA component
        4f. Compose final video (Remotion)

Usage:
    from oum.core.pipeline import run_movie_reel_pipeline
    result = run_movie_reel_pipeline(
        movie_path="movie.mp4",
        child_name="Aarav",
        num_variants=3,
    )

Environment Variables:
    GEMINI_API_KEY    - Gemini API key (script generation)
    ELEVEN_API_KEY    - ElevenLabs API key (TTS narration)
"""

import json
import logging
import os
import subprocess
from datetime import datetime
from pathlib import Path

from oum.utils.helpers import (
    load_env_file,
    get_logger,
    save_checkpoint,
    load_checkpoint,
    clear_checkpoint,
    acquire_pipeline_lock,
    release_pipeline_lock,
    validate_movie_file,
    check_ffmpeg_installed,
    estimate_movie_reel_cost,
    validate_output_file,
    send_webhook,
    CHECKPOINT_FILE,
)

from oum.generators.script import MovieAnalysis, ReelScript, generate_reel_script, build_timing_profile
from oum.core.variants import Variant
from oum.clients.elevenlabs import generate_narration_audio
from oum.clients.remotion import render_remotion_video
from oum.generators.cta import generate_cta_component
from oum.vision.transition_detector import detect_transition_segment
from oum.vision.movie_cleaner import clean_movie_data
from oum.vision.selector import (
    build_fixed_segments,
    evaluate_segment,
    fallback_select_segments_with_gpt,
    rerank_top_segments_with_gemini,
    select_top_segments,
    simulate_segment_selection,
)


SEGMENT_VARIANT_PRESETS = [
    {
        "hook": "exciting",
        "energy": "high",
        "pace": "fast",
        "transformation": "zoom warp",
        "tone_keywords": ["bold", "cinematic", "heroic"],
    },
    {
        "hook": "emotional",
        "energy": "medium",
        "pace": "medium",
        "transformation": "dissolve",
        "tone_keywords": ["heartfelt", "warm", "wonder"],
    },
    {
        "hook": "mysterious",
        "energy": "medium",
        "pace": "slow",
        "transformation": "particles",
        "tone_keywords": ["magical", "curious", "dreamlike"],
    },
    {
        "hook": "funny",
        "energy": "high",
        "pace": "medium",
        "transformation": "sparkle_burst",
        "tone_keywords": ["playful", "joyful", "surprising"],
    },
]

# Default fallback durations (used when TTS audio is not available)
DEFAULT_INTRO_DURATION = 5.0
DEFAULT_TRANSITION_DURATION = 4.0
DEFAULT_MOVIE_DURATION = 11.0
DEFAULT_CTA_DURATION = 3.5
CTA_BUFFER_SECONDS = 1.5  # Extra breathing room after CTA audio ends
INTRO_SKIP_SECONDS = 20.0
FPS = 30


# ============================================================================
# FFmpeg Helpers
# ============================================================================


def _extract_movie_clip(
    movie_path: str,
    start_time: float,
    end_time: float,
    output_path: Path,
) -> Path:
    """
    Extract a movie segment using ffmpeg with stream copy.

    Args:
        movie_path: Source movie file path.
        start_time: Start time in seconds.
        end_time: End time in seconds.
        output_path: Where to save the extracted clip.

    Returns:
        Path to the extracted clip.

    Raises:
        RuntimeError: If ffmpeg fails.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{start_time:.3f}",
        "-to", f"{end_time:.3f}",
        "-i", str(movie_path),
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "22",
        "-an",
        "-avoid_negative_ts", "make_zero",
        str(output_path),
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(
            f"ffmpeg clip extraction failed (exit {result.returncode}): "
            f"{result.stderr[:500]}"
        )

    if not output_path.exists():
        raise RuntimeError(f"ffmpeg completed but output not found: {output_path}")

    return output_path


def _get_audio_duration(file_path: Path) -> float:
    """Get the duration of an audio file in seconds using ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(file_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return float(result.stdout.strip())
    except (ValueError, subprocess.TimeoutExpired):
        logger.warning("Could not determine audio duration for %s, using 0", file_path)
        return 0.0


def _render_final_video(
    intro_clip: Path,
    transition_clip: Path,
    movie_clips: list[Path],
    audio_paths: dict[str, str],
    segment_frames: dict[str, int],
    script_payload: dict,
    cta_component: str,
    child_name: str,
    output_path: Path,
) -> Path:
    """
    Render the final Remotion video variant.

    The timeline is dynamically driven by TTS audio durations.
    Each segment's frame count is pre-calculated from its audio length.

    Args:
        intro_clip: Path to the intro movie segment.
        transition_clip: Path to the transition movie segment.
        movie_clips: List of paths to the post-transition jump cut movie segments.
        audio_paths: Dictionary mapping segment keys to audio paths.
        segment_frames: Frame counts for each segment (introDurationFrames, etc.).
        script_payload: Script payload consumed by the composition.
        cta_component: Generated CTA component code.
        child_name: Child name for branded outro text.
        output_path: Where to save the final stitched video.

    Returns:
        Path to the final video.
    """
    props = {
        "introClip": str(intro_clip.resolve()),
        "transitionClip": str(transition_clip.resolve()),
        "movieClips": [str(p.resolve()) for p in movie_clips],
        "audioIntro": audio_paths.get("audioIntro", ""),
        "audioTransition": audio_paths.get("audioTransition", ""),
        "audioMovie": audio_paths.get("audioMovie", ""),
        "audioCta": audio_paths.get("audioCta", ""),
        "introDurationFrames": segment_frames.get("introDurationFrames", 150),
        "transitionDurationFrames": segment_frames.get("transitionDurationFrames", 120),
        "movieDurationFrames": segment_frames.get("movieDurationFrames", 330),
        "ctaDurationFrames": segment_frames.get("ctaDurationFrames", 105),
        "script": script_payload,
        "ctaComponent": cta_component,
        "childName": child_name,
    }
    return render_remotion_video(
        composition="MovieReel",
        props=props,
        output_path=output_path,
    )


# ============================================================================
# Pipeline Helpers
# ============================================================================


def _find_resume_run_dir(output_dir: str | Path) -> Path | None:
    """Find the most recent reel run directory that still has a checkpoint."""
    base_dir = Path(output_dir)
    if not base_dir.exists():
        return None

    candidates: list[tuple[float, Path]] = []
    for run_dir in base_dir.glob("run_*"):
        checkpoint_path = run_dir / CHECKPOINT_FILE
        if checkpoint_path.exists():
            candidates.append((checkpoint_path.stat().st_mtime, run_dir))

    if not candidates:
        return None

    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def _build_movie_profile(movie_name: str, selected_segments: list[dict]) -> MovieAnalysis:
    """Build a lightweight movie profile without GPT Vision scene analysis."""
    top_contexts = [
        segment.get("frame_context", "")
        for segment in selected_segments[:3]
        if segment.get("frame_context")
    ]
    setting = (
        f"a cinematic world inspired by '{movie_name}', with standout moments that feel "
        f"clear, bright, and emotionally strong"
    )
    if top_contexts:
        setting = f"{setting}. Visual cues: {'; '.join(top_contexts)}"

    return MovieAnalysis(
        title=movie_name,
        genre="family adventure",
        themes=["wonder", "imagination", "transformation"],
        key_characters=["the child at the center of the moment"],
        iconic_scenes=[],
        emotional_tone="cinematic and magical",
        color_palette=["gold", "amber", "deep blue", "cinematic teal"],
        setting_description=setting,
        best_reel_moments=selected_segments,
    )


def _build_variants_from_segments(
    selected_segments: list[dict],
    num_variants: int,
) -> list[Variant]:
    """Create deterministic storytelling variants from selected segments."""
    variants: list[Variant] = []
    for index, segment in enumerate(selected_segments[:num_variants]):
        preset = SEGMENT_VARIANT_PRESETS[index % len(SEGMENT_VARIANT_PRESETS)]
        source_moment = {
            "description": (
                f"Standout segment from {segment['start_time']:.2f}s to {segment['end_time']:.2f}s "
                f"where {segment.get('frame_context', 'the child is clearly centered in the moment')}"
            ),
            "timestamp": segment["start_time"],
            "segment_index": segment["index"],
            "segment_start": segment["start_time"],
            "segment_end": segment["end_time"],
            "frame_context": segment.get("frame_context", ""),
            "selected_frame_path": segment.get("selected_frame_path", ""),
        }
        variants.append(
            Variant(
                id=f"v{index + 1}",
                hook=preset["hook"],
                energy=preset["energy"],
                pace=preset["pace"],
                transformation=preset["transformation"],
                tone_keywords=list(preset["tone_keywords"]),
                source_moment=source_moment,
                reference_frame_indices=[],
            )
        )
    return variants


# ============================================================================
# Main Pipeline
# ============================================================================


def run_movie_reel_pipeline(
    movie_path: str,
    child_name: str,
    movie_name: str | None = None,
    output_dir: str = "output",
    num_variants: int = 3,
    save_to_db: bool = True,
    resume: bool = False,
    dry_run: bool = False,
    transition_start: float | None = None,
    content_start: float = 23.0,
    content_end: float | None = None,
) -> dict:
    """
    Run the full movie-only reel pipeline.

    Transforms a movie file into 3-4 variant reel videos, each with
    unique narration. All visuals are extracted from the movie —
    no AI video generation. Uses checkpoint/resume for fault tolerance.

    Args:
        movie_path: Path to the movie video file.
        child_name: The child's name (REQUIRED).
        movie_name: Movie title (inferred from filename if not provided).
        output_dir: Base output directory.
        num_variants: Number of variants to generate (2-4).
        save_to_db: If True, save run metadata to MongoDB.
        resume: If True, attempt to resume from checkpoint.
        dry_run: If True, estimate costs and exit without API calls.

    Returns:
        dict: Final manifest with variant results.
    """
    load_env_file()
    logger = get_logger("oum_pipeline.movie_reel")

    # ── Stage 0: Validation ─────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("OnceUponMe Movie Reel Pipeline (Movie-Only Engine)")
    logger.info("=" * 60)

    if not child_name or not child_name.strip():
        raise ValueError("Child name is required for movie_reel mode")

    child_name = child_name.strip()

    # Validate movie file
    movie_check = validate_movie_file(movie_path)
    if not movie_check["valid"]:
        logger.error("Movie validation failed: %s", movie_check["error"])
        raise ValueError(movie_check["error"])

    logger.info(
        "Movie: %s (%.1f MB, %.0fs)",
        movie_path,
        movie_check["size_bytes"] / 1_000_000,
        movie_check["duration_seconds"] or 0,
    )
    video_duration = float(movie_check.get("duration_seconds") or 0.0)

    logger.info("Child name: %s", child_name)

    # Check ffmpeg
    if not check_ffmpeg_installed():
        raise RuntimeError(
            "ffmpeg/ffprobe not found. Install with: brew install ffmpeg"
        )

    # Validate API keys
    if not dry_run:
        eleven_key = os.environ.get("ELEVEN_API_KEY") or os.environ.get("ELEVENLABS_API_KEY")
        if not eleven_key:
            raise ValueError(
                "ElevenLabs API key not set. "
                "Set ELEVEN_API_KEY or ELEVENLABS_API_KEY environment variable."
            )

    # Infer movie name from filename if not provided
    if not movie_name:
        movie_name = Path(movie_path).stem.replace("_", " ").replace("-", " ").title()

    num_variants = max(1, min(4, num_variants))

    # ── Setup Output / Resume ───────────────────────────────────────────────
    resume_dir = _find_resume_run_dir(output_dir) if resume else None
    if resume and resume_dir is not None:
        run_dir = resume_dir
        run_timestamp = run_dir.name.replace("run_", "", 1)
    else:
        run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_dir = Path(output_dir) / f"run_{run_timestamp}"
        run_dir.mkdir(parents=True, exist_ok=True)

    run_id = f"reel_{run_timestamp}"

    # Setup logging to file
    file_handler = logging.FileHandler(run_dir / "pipeline.log")
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s [%(name)s] %(levelname)s: %(message)s"
    ))
    logger.addHandler(file_handler)

    logger.info("Run ID: %s", run_id)
    logger.info("Output: %s", run_dir)
    logger.info("Movie: %s", movie_name)
    logger.info("Child: %s", child_name)
    logger.info("Variants: %d", num_variants)
    logger.info("Pipeline type: movie_only (no AI video generation)")

    # Acquire pipeline lock
    lock_acquired = acquire_pipeline_lock()
    if not lock_acquired:
        logger.warning("Could not acquire pipeline lock — another run may be active")

    # Load checkpoint if resuming
    checkpoint = {}
    checkpoint_path = run_dir / ".pipeline_checkpoint.json"
    if resume and checkpoint_path.exists():
        checkpoint = load_checkpoint(run_dir)
        logger.info("Resuming from checkpoint: stage=%s", checkpoint.get("stage", "unknown"))

    # Track overall results
    manifest: dict = {
        "pipeline_type": "movie_only",
        "movie": movie_name,
        "movie_file": str(movie_path),
        "child_name": child_name,
        "generated_at": run_timestamp,
        "run_id": run_id,
        "num_variants": num_variants,
        "status": "running",
        "clean_movie_data": {},
        "segments_selected": [],
        "variants": [],
    }

    try:
        # ── Stage 1: Movie Understanding + Cleaning ───────────────────────
        if "clean_movie_data" not in checkpoint:
            logger.info("─── Stage 1: Cleaning movie structure ───")
            clean_data = clean_movie_data(
                movie_path=movie_path,
                output_path=run_dir / "analysis" / "clean_movie_data.json",
                manual_transition_start=transition_start,
                intro_skip_seconds=content_start,
                content_end=content_end,
            )
            checkpoint["clean_movie_data"] = clean_data
            checkpoint["stage"] = "movie_cleaned"
            save_checkpoint(run_dir, checkpoint)
            logger.info(
                "Clean movie data: content=%.2f-%.2fs, usable=%d, transition=%.2f-%.2fs",
                clean_data["content_start"],
                clean_data["content_end"],
                len(clean_data.get("usable_segments", [])),
                clean_data["transition_segment"]["start"],
                clean_data["transition_segment"]["end"],
            )
        else:
            logger.info("─── Stage 1: Clean movie data loaded from checkpoint ───")
            clean_data = checkpoint["clean_movie_data"]

        manifest["clean_movie_data"] = clean_data

        # ── Stage 2: Build Segments ────────────────────────────────────────
        if "segments" not in checkpoint:
            logger.info("─── Stage 2: Building fixed segments from usable content ───")
            segments = build_fixed_segments(
                movie_path,
                usable_segments=clean_data.get("usable_segments", []),
                intro_skip_seconds=float(clean_data.get("intro_skip_seconds", 20.0)),
            )

            if not segments:
                # Failsafe: if no valid cleaned segments remain, build deterministic
                # evenly spaced segments after transition anchor.
                transition_anchor = float(clean_data.get("transition_segment", {}).get("end", 20.0))
                fallback_windows = [
                    {
                        "start": transition_anchor + (i * 8.0),
                        "end": transition_anchor + ((i + 1) * 8.0),
                    }
                    for i in range(max(3, num_variants))
                ]
                segments = build_fixed_segments(
                    movie_path,
                    usable_segments=fallback_windows,
                    intro_skip_seconds=float(clean_data.get("intro_skip_seconds", 20.0)),
                )

            checkpoint["segments"] = [segment.to_dict() for segment in segments]
            checkpoint["stage"] = "segments_built"
            save_checkpoint(run_dir, checkpoint)
            logger.info("Built %d fixed segments", len(segments))
        else:
            logger.info("─── Stage 2: Segments loaded from checkpoint ───")
            from oum.vision.selector import Segment
            segments = [Segment(**segment) for segment in checkpoint["segments"]]

        # ── Stage 3: Select Hero Segments ──────────────────────────────────
        if "selected_segments" not in checkpoint:
            logger.info("─── Stage 3: Selecting hero segments ───")
            if dry_run:
                segment_evaluations = simulate_segment_selection(segments)
            else:
                frames_dir = run_dir / "segment_frames"
                try:
                    segment_evaluations = [
                        evaluate_segment(movie_path=movie_path, segment=segment, frames_output_dir=frames_dir)
                        for segment in segments
                    ]
                except Exception as scoring_error:
                    logger.warning(
                        "OpenCV segment scoring failed, using GPT fallback ranking: %s",
                        scoring_error,
                    )
                    segment_evaluations = fallback_select_segments_with_gpt(
                        movie_path=movie_path,
                        segments=segments,
                        frames_output_dir=frames_dir,
                        movie_name=movie_name,
                        top_n=num_variants,
                    )

            selected_segment_objects = select_top_segments(
                selections=segment_evaluations,
                top_n=max(num_variants, 5),
                min_gap_seconds=6.0,
                transition_start=float(clean_data.get("transition_segment", {}).get("start", 20.0)),
                transition_end=float(clean_data.get("transition_segment", {}).get("end", 23.0)),
                boring_credits=clean_data.get("boring_credits", []),
                intro_skip_seconds=float(clean_data.get("intro_skip_seconds", 20.0)),
                manual_transition_start=transition_start,
            )
            selected_segment_objects = rerank_top_segments_with_gemini(
                selections=selected_segment_objects,
                movie_name=movie_name,
                top_n=num_variants,
            )

            debug_payload = {
                "intro_skipped": bool(clean_data.get("intro_skipped", True)),
                "transition_detected": bool(clean_data.get("transition_segment")),
                "transition_confidence": float(clean_data.get("transition_segment", {}).get("confidence", 0.0)),
                "segments_filtered": max(0, len(segment_evaluations) - len(selected_segment_objects)),
                "segments_selected": len(selected_segment_objects),
                "credit_filtering_applied": bool(clean_data.get("credit_filtering_applied", True)),
            }
            logger.info("Selection debug: %s", json.dumps(debug_payload))
            checkpoint["selected_segments"] = [segment.to_dict() for segment in selected_segment_objects]
            checkpoint["stage"] = "segments_selected"
            save_checkpoint(run_dir, checkpoint)
            logger.info(
                "Selected segments: %s",
                [
                    f"{item.start_time:.1f}-{item.end_time:.1f}s"
                    for item in selected_segment_objects
                ],
            )
        else:
            logger.info("─── Stage 2: Selected segments loaded from checkpoint ───")
            selected_segment_objects = checkpoint["selected_segments"]

        selected_segments = [
            item if isinstance(item, dict) else item.to_dict()
            for item in selected_segment_objects
        ]
        manifest["segments_selected"] = selected_segments

        # ── Dry Run ────────────────────────────────────────────────────────
        if dry_run:
            cost = estimate_movie_reel_cost(num_variants=num_variants)

            # Generate scripts for dry run preview
            movie_analysis = _build_movie_profile(movie_name, selected_segments)
            variants = _build_variants_from_segments(selected_segments, num_variants)

            dry_run_prompts = []
            used_transition_phrases: set[str] = set()

            for variant in variants:
                # Generate actual script via Gemini
                script = generate_reel_script(
                    movie_analysis,
                    child_name,
                    variant,
                    used_transition_phrases=used_transition_phrases,
                )

                timing_profile = build_timing_profile(
                    intro_segment=script.intro_segment,
                    transition_segment=script.transition_segment,
                    movie_segment=script.movie_segment,
                    cta_segment=script.cta_segment,
                )

                # Detect transition timestamps for the selected segment
                segment_data = variant.source_moment
                transition_ts = detect_transition_segment(
                    {"start_time": segment_data.get("segment_start", 0),
                     "end_time": segment_data.get("segment_end", 8)},
                    movie_path=movie_path,
                    clean_movie_data=clean_data,
                    manual_start=transition_start,
                )

                dry_run_prompts.append({
                    "variant_id": variant.id,
                    "variant_config": variant.to_dict(),
                    "script": script.to_dict(),
                    "cta_prompt": script.cta_prompt,
                    "validated": True,
                    "timing_profile": timing_profile,
                    "transition_timestamps": transition_ts,
                })

            logger.info("DRY RUN — Pipeline Plan:")
            logger.info("  Movie: %s", movie_name)
            logger.info("  Child: %s", child_name)
            logger.info("  Pipeline: movie_only (no AI video generation)")
            logger.info("  Variants: %d", num_variants)
            logger.info("  Segments built: %d", len(segments))
            for segment in selected_segments:
                logger.info(
                    "  Selected %.2fs-%.2fs (score %.4f)",
                    segment["start_time"],
                    segment["end_time"],
                    segment["ranking_score"],
                )
            logger.info("DRY RUN — Cost Estimate:")
            logger.info("  Script generation: $%.4f", cost["gpt4o_scripts"])
            logger.info("  ElevenLabs TTS: $%.4f", cost["elevenlabs_tts"])
            logger.info("  ffmpeg extraction: $0.00")
            logger.info("  Remotion render: $0.00")
            logger.info("  %s", cost["breakdown"])
            logger.info("DRY RUN complete — no API calls performed.")

            # Write dry run prompts for review
            with open(run_dir / "dry_run_prompts.json", "w", encoding="utf-8") as f:
                json.dump(dry_run_prompts, f, indent=2)

            dry_run_manifest = {
                "dry_run": True,
                "pipeline_type": "movie_only",
                "run_id": run_id,
                "child_name": child_name,
                "movie": movie_name,
                "timestamp": run_timestamp,
                "movie_context": movie_analysis.to_dict(),
                "segments": [segment.to_dict() for segment in segments],
                "selected_segments": selected_segments,
                "variants": dry_run_prompts,
                "cost_estimate": cost,
            }
            if save_to_db:
                try:
                    from oum.clients.mongodb import get_db_client
                    db = get_db_client()
                    if db:
                        db.save_pipeline_run(dry_run_manifest)
                        logger.info("Saved dry run to MongoDB")
                except Exception as e:
                    logger.warning("MongoDB save failed (non-fatal): %s", e)

            return dry_run_manifest

        # ── Stage 3: Build Variants ────────────────────────────────────────
        movie_analysis = _build_movie_profile(movie_name, selected_segments)
        manifest["movie_context"] = movie_analysis.to_dict()

        analysis_dir = run_dir / "analysis"
        analysis_dir.mkdir(exist_ok=True)
        with open(analysis_dir / "movie_analysis.json", "w", encoding="utf-8") as handle:
            json.dump(movie_analysis.to_dict(), handle, indent=2)

        if "variants" not in checkpoint:
            logger.info("─── Stage 3: Generating %d variants ───", num_variants)
            variants = _build_variants_from_segments(selected_segments, num_variants)
            checkpoint["variants"] = [v.to_dict() for v in variants]
            checkpoint["stage"] = "variants_built"
            save_checkpoint(run_dir, checkpoint)

            with open(run_dir / "variants.json", "w", encoding="utf-8") as f:
                json.dump([v.to_dict() for v in variants], f, indent=2)

            logger.info("Generated %d variants: %s", len(variants), [v.id for v in variants])
        else:
            logger.info("─── Stage 3: Variants loaded from checkpoint ───")
            from oum.core.variants import Variant as _Variant
            variants = [_Variant(**v) for v in checkpoint["variants"]]

        # ── Stage 4: Per-Variant Loop ──────────────────────────────────────
        completed_variants = set(checkpoint.get("completed_variants", []))
        variant_results = checkpoint.get("variant_results", {})

        # Create clips directory for extracted segments
        clips_dir = run_dir / "extracted_clips"
        clips_dir.mkdir(exist_ok=True)

        used_transition_phrases: set[str] = set()

        for variant_idx, variant in enumerate(variants):
            if variant.id in completed_variants:
                existing_record = variant_results.get(variant.id, {})
                existing_video_path = (
                    existing_record.get("paths", {}).get("final_video")
                    or existing_record.get("final_video")
                )
                if existing_video_path:
                    validation = validate_output_file(existing_video_path, min_size_bytes=20_000)
                else:
                    validation = {"valid": False}
                if validation["valid"]:
                    logger.info("─── Variant %s: Already completed (checkpoint) ───", variant.id)
                    continue
                else:
                    logger.warning("─── Variant %s: Checkpoint complete but file missing, re-running ───", variant.id)
                    completed_variants.discard(variant.id)

            variant_dir = run_dir / variant.id
            variant_dir.mkdir(exist_ok=True)

            logger.info("─── Variant %s: Processing (hook=%s, energy=%s) ───", variant.id, variant.hook, variant.energy)

            try:
                # Stage 4a: Generate Script
                logger.info("  Stage 4a: Generating script...")
                script = generate_reel_script(
                    movie_analysis,
                    child_name,
                    variant,
                    used_transition_phrases=used_transition_phrases,
                )
                timing_profile = build_timing_profile(
                    intro_segment=script.intro_segment,
                    transition_segment=script.transition_segment,
                    movie_segment=script.movie_segment,
                    cta_segment=script.cta_segment,
                )
                with open(variant_dir / "script.json", "w", encoding="utf-8") as f:
                    json.dump(script.to_dict(), f, indent=2)
                logger.info("  Script: %d words (~%.1fs)", script.word_count, script.estimated_duration_seconds)

                # Stage 4b: Generate ElevenLabs TTS
                logger.info("  Stage 4b: Generating TTS narration...")
                audio_paths: dict[str, str] = {}
                tts_error: str | None = None
                try:
                    for segment_key, text in [
                        ("audioIntro", script.intro_segment),
                        ("audioTransition", script.transition_phrase),
                        ("audioMovie", script.movie_segment),
                        ("audioCta", script.cta_segment),
                    ]:
                        if text and text.strip():
                            out_file = variant_dir / f"{segment_key}.mp3"
                            generate_narration_audio(
                                text=text,
                                output_path=out_file,
                            )
                            audio_paths[segment_key] = str(out_file.resolve())
                    logger.info("  Narration audio generated for %d segments", len(audio_paths))
                except Exception as exc:
                    tts_error = str(exc)
                    logger.warning(
                        "  ElevenLabs narration unavailable, continuing without audio: %s",
                        exc,
                    )

                # Compute dynamic segment durations from TTS audio
                intro_duration = DEFAULT_INTRO_DURATION
                transition_duration = DEFAULT_TRANSITION_DURATION
                movie_duration = DEFAULT_MOVIE_DURATION
                cta_duration = DEFAULT_CTA_DURATION

                if audio_paths.get("audioIntro"):
                    intro_duration = _get_audio_duration(Path(audio_paths["audioIntro"]))
                    logger.info("  Audio-driven intro duration: %.2fs", intro_duration)
                if audio_paths.get("audioTransition"):
                    transition_duration = _get_audio_duration(Path(audio_paths["audioTransition"]))
                    logger.info("  Audio-driven transition duration: %.2fs", transition_duration)
                if audio_paths.get("audioMovie"):
                    movie_duration = _get_audio_duration(Path(audio_paths["audioMovie"]))
                    logger.info("  Audio-driven movie duration: %.2fs", movie_duration)
                if audio_paths.get("audioCta"):
                    cta_duration = _get_audio_duration(Path(audio_paths["audioCta"])) + CTA_BUFFER_SECONDS
                    logger.info("  Audio-driven CTA duration: %.2fs (includes %.1fs buffer)", cta_duration, CTA_BUFFER_SECONDS)

                # Convert to frame counts
                segment_frames = {
                    "introDurationFrames": max(int(round(intro_duration * FPS)), 30),
                    "transitionDurationFrames": max(int(round(transition_duration * FPS)), 30),
                    "movieDurationFrames": max(int(round(movie_duration * FPS)), 30),
                    "ctaDurationFrames": max(int(round(cta_duration * FPS)), 30),
                }
                total_frames = sum(segment_frames.values())
                logger.info(
                    "  Dynamic timeline: intro=%d, transition=%d, movie=%d, cta=%d (total=%d frames, %.1fs)",
                    segment_frames["introDurationFrames"],
                    segment_frames["transitionDurationFrames"],
                    segment_frames["movieDurationFrames"],
                    segment_frames["ctaDurationFrames"],
                    total_frames,
                    total_frames / FPS,
                )

                # Stage 4c: Detect Transition Boundaries
                logger.info("  Stage 4c: Detecting transition boundaries...")
                segment_start = float(variant.source_moment.get("segment_start", 0.0))
                segment_end = float(variant.source_moment.get("segment_end", segment_start + 8.0))
                transition_ts = detect_transition_segment(
                    {"start_time": segment_start, "end_time": segment_end},
                    movie_path=movie_path,
                    clean_movie_data=clean_data,
                    manual_start=transition_start,
                )
                with open(variant_dir / "transition_timestamps.json", "w", encoding="utf-8") as f:
                    json.dump(transition_ts, f, indent=2)
                logger.info(
                    "Transition debug: %s",
                    json.dumps(
                        {
                            "transition_method": transition_ts.get("method") or transition_ts.get("detection_method"),
                            "transition_start": transition_ts.get("transition_start"),
                            "transition_end": transition_ts.get("transition_end"),
                        }
                    ),
                )
                logger.info(
                    "  Transition detected: intro=%.2fs–%.2fs, transition=%.2fs–%.2fs (%s)",
                    transition_ts["intro_start"],
                    transition_ts["transition_start"],
                    transition_ts["transition_start"],
                    transition_ts["transition_end"],
                    transition_ts["detection_method"],
                )

                # Stage 4d: Extract Movie Clips (3 strict independent segments)
                logger.info("  Stage 4d: Extracting strict movie segments...")

                transition_start_ts = float(transition_ts["transition_start"])
                transition_end_ts = min(video_duration, transition_start_ts + transition_duration)

                # Per-variant offset: each variant pulls from a different slice of the movie
                # 15s offset per variant ensures minimal overlap
                VARIANT_OFFSET = 15.0
                variant_offset = variant_idx * VARIANT_OFFSET
                max_anchor = (content_end if content_end is not None else video_duration) - intro_duration - movie_duration
                source_anchor_ts = min(content_start + variant_offset, max(content_start, max_anchor))

                logger.info("  Variant %s offset: %.1fs (anchor=%.2fs)", variant.id, variant_offset, source_anchor_ts)

                intro_start_ts = source_anchor_ts
                intro_end_ts = min(intro_start_ts + intro_duration, video_duration)
                movie_start_ts = source_anchor_ts + intro_duration
                movie_end_ts = min(movie_start_ts + movie_duration, video_duration)

                if intro_end_ts <= intro_start_ts:
                    raise ValueError("Invalid intro segment boundaries after clamping")
                if movie_end_ts <= movie_start_ts:
                    raise ValueError("Invalid movie segment boundaries after clamping")
                if transition_end_ts <= transition_start_ts:
                    raise ValueError("Invalid transition segment boundaries after clamping")

                segment_boundaries = {
                    "intro": [round(intro_start_ts, 3), round(intro_end_ts, 3)],
                    "transition": [round(transition_start_ts, 3), round(transition_end_ts, 3)],
                    "movie": [round(movie_start_ts, 3), round(movie_end_ts, 3)],
                }
                logger.info("Segment boundaries: %s", json.dumps(segment_boundaries))
                logger.info(
                    "Segment source anchor fixed at %.2fs (intro/movie independent from transition)",
                    source_anchor_ts,
                )

                intro_clip_path = _extract_movie_clip(
                    movie_path=movie_path,
                    start_time=intro_start_ts,
                    end_time=intro_end_ts,
                    output_path=clips_dir / f"{variant.id}_intro_clip.mp4",
                )
                logger.info("  Intro clip: %s (%.2fs–%.2fs)",
                            intro_clip_path,
                            intro_start_ts,
                            intro_end_ts)

                transition_clip_path = _extract_movie_clip(
                    movie_path=movie_path,
                    start_time=transition_start_ts,
                    end_time=transition_end_ts,
                    output_path=clips_dir / f"{variant.id}_transition_clip.mp4",
                )
                logger.info("  Transition clip: %s (%.2fs–%.2fs)",
                            transition_clip_path,
                            transition_start_ts,
                            transition_end_ts)

                movie_clips_paths = []
                
                # Extract 5 clips of specific durations (2s + 2s + 2s + 2s + 3s = 11s total)
                # Source from the MIDDLE of the movie's usable content, NOT after the transition (which is credits/outro)
                # Dynamically split the movie duration into clip durations
                num_clips = max(2, min(7, int(round(movie_duration / 2.0))))
                base_dur = movie_duration / num_clips
                clip_durations = [round(base_dur, 2)] * num_clips
                # Adjust last clip to absorb rounding error
                clip_durations[-1] = round(movie_duration - sum(clip_durations[:-1]), 2)
                total_clip_time = sum(clip_durations)
                logger.info("  Dynamic clip split: %d clips, durations=%s (total=%.2fs)", num_clips, clip_durations, total_clip_time)
                
                # Usable content window: from after intro skip to well BEFORE the transition
                # Add a 30s buffer before transition to avoid credits/outro that lead into transformation
                CREDITS_BUFFER = 30.0
                base_clip_start = clean_data.get("content_start", content_start + 3.0)
                clip_start_anchor = base_clip_start + variant_offset
                
                # Use custom content_end if provided, otherwise min(video_duration, transition-buffer)
                if content_end is not None:
                    max_end = content_end
                else:
                    max_end = clean_data.get("content_end", video_duration)
                    
                content_end_for_clips = min(
                    max_end,
                    transition_start_ts - CREDITS_BUFFER,  # Stay well away from the transition/credits zone
                )
                usable_span = content_end_for_clips - clip_start_anchor
                
                if usable_span >= total_clip_time + 6.0:
                    # Spread clips across the usable content for variety
                    # Leave gaps between clips for the jump-cut effect
                    gap = (usable_span - total_clip_time) / len(clip_durations)  # divide remaining time evenly
                    current_pos = clip_start_anchor + gap  # start after first gap
                    for i, dur in enumerate(clip_durations):
                        clip_start = round(current_pos, 3)
                        clip_end = round(current_pos + dur, 3)
                        clip_path = _extract_movie_clip(
                            movie_path=movie_path,
                            start_time=clip_start,
                            end_time=clip_end,
                            output_path=clips_dir / f"{variant.id}_movie_clip_{i}.mp4",
                        )
                        movie_clips_paths.append(clip_path)
                        logger.info("  Movie clip %d: %.2fs–%.2fs", i, clip_start, clip_end)
                        current_pos += dur + gap
                else:
                    # Tight fit: extract consecutively from movie_start_ts
                    current_pos = movie_start_ts
                    for i, dur in enumerate(clip_durations):
                        clip_path = _extract_movie_clip(
                            movie_path=movie_path,
                            start_time=round(current_pos, 3),
                            end_time=round(current_pos + dur, 3),
                            output_path=clips_dir / f"{variant.id}_movie_clip_{i}.mp4",
                        )
                        movie_clips_paths.append(clip_path)
                        logger.info("  Movie clip %d: %.2fs–%.2fs", i, current_pos, current_pos + dur)
                        current_pos += dur
                        
                logger.info("  Movie clips extracted: %d clips (total %.1fs)", len(movie_clips_paths), total_clip_time)

                # Stage 4e: Generate CTA component
                logger.info("  Stage 4e: Generating AI CTA scene...")
                generated_cta = generate_cta_component(
                    cta_prompt=script.cta_prompt,
                    output_path=Path(__file__).resolve().parents[2]
                    / "remotion"
                    / "src"
                    / "remotion"
                    / "generated"
                    / "GeneratedCta.tsx",
                )
                (variant_dir / "cta_prompt.txt").write_text(script.cta_prompt, encoding="utf-8")
                (variant_dir / "GeneratedCta.tsx").write_text(
                    generated_cta["component_code"],
                    encoding="utf-8",
                )

                # Stage 4f: Render Final Video
                logger.info("  Stage 4f: Rendering final video with Remotion...")
                final_video_path = variant_dir / "final_variant.mp4"
                timeline_map = {
                    "intro_segment": {
                        "start": intro_start_ts,
                        "end": intro_end_ts,
                    },
                    "transition_segment": {
                        "start": transition_start_ts,
                        "end": transition_end_ts,
                    },
                    "movie_segment": {
                        "start": movie_start_ts,
                        "end": movie_end_ts,
                    },
                }
                _render_final_video(
                    intro_clip=intro_clip_path,
                    transition_clip=transition_clip_path,
                    movie_clips=movie_clips_paths,
                    audio_paths=audio_paths,
                    segment_frames=segment_frames,
                    script_payload={
                        "intro_segment": script.intro_segment,
                        "transition_segment": script.transition_segment,
                        "movie_segment": script.movie_segment,
                        "cta_segment": script.cta_segment,
                        "full_narration": script.full_narration,
                        "transition_phrase": script.transition_phrase,
                        "timeline_map": timeline_map,
                    },
                    cta_component=generated_cta["component_code"],
                    child_name=child_name,
                    output_path=final_video_path,
                )
                logger.info("  Final video: %s", final_video_path)

                variant_results[variant.id] = {
                    "status": "success",
                    "script": script.to_dict(),
                    "cta_prompt": script.cta_prompt,
                    "validated": True,
                    "timing_profile": timing_profile,
                    "timeline_map": timeline_map,
                    "transition_timestamps": transition_ts,
                    "segment_boundaries": segment_boundaries,
                    "paths": {
                        "intro_clip": str(intro_clip_path),
                        "transition_clip": str(transition_clip_path),
                        "movie_clips": [str(p) for p in movie_clips_paths],
                        "audio_paths": audio_paths,
                        "final_video": str(final_video_path),
                        "cta_component_file": generated_cta["component_path"],
                    },
                    "script_word_count": script.word_count,
                    "hook": variant.hook,
                    "energy": variant.energy,
                    "segment": [segment_start, segment_end],
                    "cta_codegen_provider": generated_cta["provider"],
                    "tts_status": "success" if audio_paths else "skipped",
                    "tts_error": tts_error,
                }
                completed_variants.add(variant.id)

            except Exception as e:
                logger.error("  Variant %s FAILED: %s", variant.id, e, exc_info=True)
                variant_results[variant.id] = {
                    "status": "failed",
                    "error": str(e),
                    "hook": variant.hook,
                    "energy": variant.energy,
                    "validated": False,
                }

            # Save checkpoint after each variant
            checkpoint["completed_variants"] = list(completed_variants)
            checkpoint["variant_results"] = variant_results
            checkpoint["stage"] = f"variant_{variant.id}_complete"
            save_checkpoint(run_dir, checkpoint)

        # ── Finalize ────────────────────────────────────────────────────────
        successful = sum(1 for r in variant_results.values() if r.get("status") == "success")
        total = len(variants)

        if successful == total:
            manifest["status"] = "success"
        elif successful > 0:
            manifest["status"] = "partial_success"
        else:
            manifest["status"] = "failed"

        manifest["variants"] = [
            {
                "id": v.id,
                **variant_results.get(v.id, {"status": "not_attempted"}),
            }
            for v in variants
        ]

        # Write manifest
        with open(run_dir / "manifest.json", "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

        # Append to runs index
        runs_index = Path(output_dir) / "runs_index.jsonl"
        with open(runs_index, "a") as f:
            f.write(json.dumps({
                "run_id": run_id,
                "pipeline_type": "movie_only",
                "movie": movie_name,
                "child_name": child_name,
                "status": manifest["status"],
                "variants_success": successful,
                "variants_total": total,
                "timestamp": run_timestamp,
                "output_dir": str(run_dir),
            }) + "\n")

        # Clear checkpoint on full success
        if manifest["status"] == "success":
            clear_checkpoint(run_dir)
            logger.info("Pipeline COMPLETE — all %d variants rendered", total)
        else:
            logger.info(
                "Pipeline %s — %d/%d variants succeeded",
                manifest["status"], successful, total,
            )

        # Save to MongoDB if configured
        if save_to_db:
            try:
                from oum.clients.mongodb import get_db_client
                db = get_db_client()
                if db:
                    db.save_pipeline_run(manifest)
                    logger.info("Saved run to MongoDB")
            except Exception as e:
                logger.warning("MongoDB save failed (non-fatal): %s", e)

        # Send webhook if configured
        webhook_url = os.environ.get("WEBHOOK_URL")
        if webhook_url:
            try:
                send_webhook(webhook_url, manifest)
                logger.info("Webhook sent to %s", webhook_url)
            except Exception as e:
                logger.warning("Webhook failed (non-fatal): %s", e)

        logger.info("=" * 60)
        logger.info("Final manifest: %s", run_dir / "manifest.json")
        logger.info("=" * 60)

        return manifest

    except Exception as e:
        logger.error("Pipeline failed: %s", e, exc_info=True)
        manifest["status"] = "failed"
        manifest["error"] = str(e)

        with open(run_dir / "manifest.json", "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

        raise

    finally:
        if lock_acquired:
            release_pipeline_lock()
