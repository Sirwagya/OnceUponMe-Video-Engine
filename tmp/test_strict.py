import cv2
import json
import os
import sys
import numpy as np

# Ensure oum package is importable
sys.path.append(os.getcwd())

from oum.vision.transition_detector import detect_transition_segment
from oum.vision.movie_cleaner import INTRO_SKIP_SECONDS

MOVIE_PATH = "Files/Inayara/testclip.mp4"

def test_detector():
    if not os.path.exists(MOVIE_PATH):
        print(f"Error: {MOVIE_PATH} not found.")
        return

    print(f"--- Testing High-Precision Strict Detector on {MOVIE_PATH} ---")
    print(f"Intro Skip: {INTRO_SKIP_SECONDS}s")

    # Mock movie data (empty to force strict scan)
    clean_data = {}

    try:
        # We simulate a segment that covers the whole video
        result = detect_transition_segment(
            selected_segment={"start_time": 0.0, "end_time": 300.0},
            movie_path=MOVIE_PATH,
            clean_movie_data=clean_data
        )

        print("\nDetection Result:")
        print(json.dumps(result, indent=2))

        if result.get("transition_detected") and result.get("method") == "strict_black_face_v2":
            print(f"\nSUCCESS: Strict high-precision transition found at {result['transition_start']}s")
        elif result.get("transition_detected"):
            print(f"\nNOTICE: Found transition using fallback/cleaner method: {result['method']}")
        else:
            print("\nNOTICE: No strict transition detected (pure fallback used)")

    except Exception as e:
        print(f"\nError during detection: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_detector()
