"""
Legacy test script — updated for the movie-only pipeline.
Tests segment selection, script generation, and transition detection.
"""

import sys
from pathlib import Path
import os

env_file = Path(".env")
if env_file.exists():
    for line in env_file.read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            k, v = line.split("=", 1)
            os.environ[k.strip()] = v.strip().strip("'\"")

from oum.vision.selector import build_fixed_segments, evaluate_segment, select_top_segments
from oum.generators.script import generate_reel_script
from oum.core.pipeline import _build_movie_profile, _build_variants_from_segments
from oum.vision.transition_detector import detect_transition_segment


def main():
    movie_path = Path("testclip.mp4")
    child_name = "Inayara"

    if not movie_path.exists():
        print(f"Error: {movie_path} not found.")
        sys.exit(1)

    print("─── Stage 1: Building and Scoring Segments ───")
    frames_dir = Path("test_frames_out")
    frames_dir.mkdir(exist_ok=True)

    segments = build_fixed_segments(movie_path)
    evaluated = []
    # Test only first 5 segments to keep it fast
    for s in segments[:5]:
        evaluated.append(evaluate_segment(movie_path, s, frames_dir))

    selected = select_top_segments(evaluated, top_n=3)

    top_ranges = [f"{s.start_time}-{s.end_time}" for s in selected]
    print(f"Top 3 Segments: {top_ranges}")

    print("\n─── Stage 2: Building Movie Profile ───")
    movie_analysis = _build_movie_profile("Testclip", [s.to_dict() for s in selected])

    print(f"Detected Setting: {movie_analysis.setting_description}")
    print(f"Tone: {movie_analysis.emotional_tone}")

    print("\n─── Stage 3: Generating Scripts and Transition Detection ───")
    variants = _build_variants_from_segments([s.to_dict() for s in selected], num_variants=3)
    used_transition_phrases: set[str] = set()

    for v in variants:
        script = generate_reel_script(
            movie_analysis,
            child_name,
            v,
            used_transition_phrases=used_transition_phrases,
        )

        print("=" * 60)
        print(f"                 VARIANT {v.id}")
        print("=" * 60)

        print("\n[🎬 SCRIPT & NARRATION]")
        print(f"Intro Segment:      {script.intro_segment}")
        print(f"Transition Segment: {script.transition_segment}")
        print(f"Movie Segment:      {script.movie_segment}")
        print(f"CTA Segment:        {script.cta_segment}")
        print(f"Narration:          {script.full_narration}")
        print(f"Transition Phrase:  {script.transition_phrase}")

        print("\n[🔍 TRANSITION DETECTION]")
        segment_start = float(v.source_moment.get("segment_start", 0))
        segment_end = float(v.source_moment.get("segment_end", 8))
        transition_ts = detect_transition_segment(
            {"start_time": segment_start, "end_time": segment_end},
            movie_path=str(movie_path),
        )
        print(f"Intro:      {transition_ts['intro_start']:.2f}s – {transition_ts['transition_start']:.2f}s")
        print(f"Transition: {transition_ts['transition_start']:.2f}s – {transition_ts['transition_end']:.2f}s")
        print(f"Movie:      {transition_ts['transition_end']:.2f}s – {transition_ts['movie_end']:.2f}s")
        print(f"Method:     {transition_ts['detection_method']}")
        print("\n")


if __name__ == "__main__":
    main()
