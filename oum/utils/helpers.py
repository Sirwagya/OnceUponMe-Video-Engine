"""
Shared Utilities
=================
Common utility functions used across the video pipeline modules.
"""

import json
import logging
import os
import re
import sys
from pathlib import Path

import requests as _requests


# Approximate costs as of mid-2025 — update these constants as pricing changes

# GPT-4o pricing as of mid-2025
GPT4O_INPUT_COST_PER_1K_TOKENS = 0.005
GPT4O_OUTPUT_COST_PER_1K_TOKENS = 0.015
SYSTEM_PROMPT_TOKEN_ESTIMATE = 900

CHECKPOINT_FILE = ".pipeline_checkpoint.json"
LOCK_FILE = ".pipeline.lock"


def load_env_file(env_path: str = ".env") -> None:
    """
    Load environment variables from a .env file if it exists.

    This function reads a .env file line by line and sets environment
    variables for any KEY=VALUE pairs found. Comments (lines starting
    with #) and empty lines are ignored.

    Args:
        env_path: Path to the .env file. Defaults to ".env" in current directory.

    Note:
        Uses os.environ.setdefault() so existing env vars are not overwritten.
        Strips surrounding quotes from values.
    """
    env_file = Path(env_path)
    if env_file.exists():
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def validate_script(script_text: str) -> dict:
    """
    Validate a video script for OnceUponMe suitability before
    sending to any paid API. Returns a dict with keys:
      - valid: bool
      - warnings: list[str]
      - errors: list[str]
      - estimated_duration_seconds: int  (approx reading time)
    """
    errors: list[str] = []
    warnings: list[str] = []

    stripped = script_text.strip()

    # Word count -> estimated speaking duration at 130 wpm (children's
    # content is read slowly)
    word_count = len(stripped.split())
    estimated_duration = int((word_count / 130) * 60)

    # Must be within 30-120 seconds of spoken content
    if estimated_duration < 30:
        errors.append(
            f"Script too short (~{estimated_duration}s). "
            "OnceUponMe videos need 30–120 seconds of content."
        )
    if estimated_duration > 120:
        errors.append(
            f"Script too long (~{estimated_duration}s). "
            "Keep under 120 seconds to maintain child attention."
        )

    ascii_ratio = sum(c.isascii() for c in stripped) / max(len(stripped), 1)
    if ascii_ratio < 0.85:
        warnings.append(
            "Script may not be in English. Verify language before "
            "generating the narration audio."
        )

    adult_words = [
        "ROI", "B2B", "SaaS", "quarterly", "revenue", "enterprise",
        "stakeholder", "KPI", "metrics", "conversion", "funnel",
    ]
    found_adult = [w for w in adult_words if w.lower() in stripped.lower()]
    if found_adult:
        warnings.append(
            f"Script contains business language that may not suit "
            f"OnceUponMe's tone: {', '.join(found_adult)}"
        )

    return {
        "valid": len(errors) == 0,
        "warnings": warnings,
        "errors": errors,
        "estimated_duration_seconds": estimated_duration,
    }


def estimate_gpt4o_cost(script_text: str) -> float:
    """
    Estimate GPT-4o cost for prompt generation based on script length.
    Uses a rough 1 word = 1.3 tokens approximation.
    Output is assumed to be ~600 tokens (typical for 3-5 B-roll prompts).
    """
    input_tokens = SYSTEM_PROMPT_TOKEN_ESTIMATE + int(len(script_text.split()) * 1.3)
    output_tokens = 600
    cost = (
        (input_tokens / 1000) * GPT4O_INPUT_COST_PER_1K_TOKENS +
        (output_tokens / 1000) * GPT4O_OUTPUT_COST_PER_1K_TOKENS
    )
    return round(cost, 4)


def save_checkpoint(output_dir: str | Path, state: dict) -> None:
    """
    Save current pipeline stage progress to a checkpoint file.
    state keys: stage (str), segments (list), variants (list),
                completed_variants (list[str]), variant_results (dict),
                run_id (str)
    """
    cp = Path(output_dir) / CHECKPOINT_FILE
    cp.write_text(json.dumps(state, indent=2, default=str), encoding="utf-8")


def load_checkpoint(output_dir: str | Path) -> dict | None:
    """
    Load a checkpoint from a previous run, if it exists.
    Returns None if no checkpoint found.
    """
    cp = Path(output_dir) / CHECKPOINT_FILE
    if not cp.exists():
        return None
    try:
        return json.loads(cp.read_text(encoding="utf-8"))
    except Exception:
        return None


def clear_checkpoint(output_dir: str | Path) -> None:
    """Delete the checkpoint file after a successful run."""
    cp = Path(output_dir) / CHECKPOINT_FILE
    if cp.exists():
        cp.unlink()


def acquire_pipeline_lock(base_dir: str | Path = ".") -> bool:
    """
    Try to acquire an exclusive pipeline run lock.
    Returns True if lock acquired, False if another run is active.
    Writes current PID to the lock file.
    """
    lock = Path(base_dir) / LOCK_FILE
    if lock.exists():
        try:
            pid = int(lock.read_text(encoding="utf-8").strip())
            os.kill(pid, 0)
            return False
        except (ProcessLookupError, ValueError):
            pass
    lock.write_text(str(os.getpid()), encoding="utf-8")
    return True


def release_pipeline_lock(base_dir: str | Path = ".") -> None:
    """Release the pipeline lock."""
    lock = Path(base_dir) / LOCK_FILE
    if lock.exists():
        lock.unlink()


def get_logger(name: str = "oum_pipeline",
               log_file: str | None = "pipeline.log") -> logging.Logger:
    """
    Get a configured logger for the OnceUponMe pipeline.
    Logs to both stderr (INFO+) and a rotating file (DEBUG+).
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    ch = logging.StreamHandler(sys.stderr)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    if log_file:
        from logging.handlers import RotatingFileHandler
        fh = RotatingFileHandler(
            log_file,
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(fmt)
        logger.addHandler(fh)

    return logger


def validate_output_file(path: str | Path,
                         min_size_bytes: int = 10_000) -> dict:
    """
    Check that a generated video file exists and is a valid size.
    Returns dict with: valid (bool), path (str), size_bytes (int),
    error (str | None).
    """
    p = Path(path)
    if not p.exists():
        return {
            "valid": False,
            "path": str(p),
            "size_bytes": 0,
            "error": "File does not exist",
        }
    size = p.stat().st_size
    if size < min_size_bytes:
        return {
            "valid": False,
            "path": str(p),
            "size_bytes": size,
            "error": f"File too small ({size} bytes) — likely corrupt",
        }
    return {"valid": True, "path": str(p), "size_bytes": size, "error": None}


def send_webhook(url: str, payload: dict,
                 timeout: float = 10.0) -> bool:
    """
    POST a JSON payload to a webhook URL on pipeline completion or failure.
    Returns True on success, False on failure.
    Silent on error — webhook failure must never crash the pipeline.
    Supports any generic webhook: Slack incoming webhook, Make.com,
    n8n, Zapier, or a custom endpoint.
    """
    if not url:
        return False
    try:
        resp = _requests.post(url, json=payload, timeout=timeout)
        return resp.status_code < 300
    except Exception:
        return False


def build_webhook_payload(
    run_id: str,
    status: str,
    run_timestamp: str,
    script_preview: str,
    variants_completed: int,
    output_dir: str,
    error_message: str | None = None
) -> dict:
    """Build a standardized webhook payload for OnceUponMe pipeline events."""
    return {
        "service": "onceuponme_pipeline",
        "run_id": run_id,
        "status": status,
        "timestamp": run_timestamp,
        "script_preview": script_preview[:100],
        "variants_completed": variants_completed,
        "output_dir": output_dir,
        "error": error_message,
    }


# ============================================================================
# JSON Parsing Utilities
# ============================================================================


def extract_json_from_text(text: str) -> dict:
    """
    Extract and parse JSON from text that may contain additional content.

    LLMs sometimes wrap JSON in markdown code blocks or add explanatory
    text. This function handles those cases and attempts to repair common
    JSON syntax errors.

    Args:
        text: Raw text response from the model that should contain JSON.

    Returns:
        Parsed JSON as a dictionary.

    Raises:
        json.JSONDecodeError: If JSON cannot be parsed or repaired.
    """
    text = text.strip()

    # ---- Step 1: Extract from Markdown Code Block ----
    json_block_pattern = r'```(?:json)?\s*([\s\S]*?)\s*```'
    matches = re.findall(json_block_pattern, text)
    if matches:
        text = matches[0].strip()

    # ---- Step 2: Find JSON Object Boundaries ----
    brace_start = text.find('{')
    brace_end = text.rfind('}')

    if brace_start != -1 and brace_end != -1 and brace_end > brace_start:
        text = text[brace_start:brace_end + 1]

    # ---- Step 3: Try Direct Parsing ----
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # ---- Step 4: Attempt Repair - Trailing Commas ----
    repaired = text
    repaired = re.sub(r',\s*}', '}', repaired)
    repaired = re.sub(r',\s*\]', ']', repaired)

    try:
        return json.loads(repaired)
    except json.JSONDecodeError:
        pass

    # ---- Step 5: Attempt Repair - Truncated Response ----
    last_complete = repaired.rfind('}')
    if last_complete > 0:
        bracket_pos = repaired.rfind('[')
        if bracket_pos > 0:
            test_json = repaired[:last_complete + 1]
            open_brackets = test_json.count('[') - test_json.count(']')
            open_braces = test_json.count('{') - test_json.count('}')
            test_json += ']' * open_brackets + '}' * open_braces
            try:
                return json.loads(test_json)
            except json.JSONDecodeError:
                pass

    # ---- All Repair Attempts Failed ----
    raise json.JSONDecodeError("Could not parse or repair JSON", text, 0)


# ============================================================================
# Movie Reel Pipeline Utilities
# ============================================================================

SUPPORTED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm"}

# Cost constants for movie reel mode
ELEVENLABS_COST_PER_1K_CHARS = 0.30   # ElevenLabs TTS approximate


def validate_movie_file(movie_path: str | Path) -> dict:
    """
    Validate that a movie file exists and is a supported video format.

    Returns dict with: valid (bool), path (str), size_bytes (int),
    duration_seconds (float | None), error (str | None).
    """
    import subprocess as _sp

    p = Path(movie_path)
    if not p.exists():
        return {
            "valid": False, "path": str(p), "size_bytes": 0,
            "duration_seconds": None,
            "error": f"Movie file does not exist: {p}",
        }
    if p.suffix.lower() not in SUPPORTED_VIDEO_EXTENSIONS:
        return {
            "valid": False, "path": str(p), "size_bytes": p.stat().st_size,
            "duration_seconds": None,
            "error": (
                f"Unsupported format '{p.suffix}'. "
                f"Supported: {', '.join(sorted(SUPPORTED_VIDEO_EXTENSIONS))}"
            ),
        }

    size = p.stat().st_size
    if size < 100_000:
        return {
            "valid": False, "path": str(p), "size_bytes": size,
            "duration_seconds": None,
            "error": f"Movie file too small ({size} bytes) — likely corrupt",
        }

    # Try to get duration via ffprobe
    duration: float | None = None
    try:
        result = _sp.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(p),
            ],
            capture_output=True, text=True, timeout=15,
        )
        if result.returncode == 0 and result.stdout.strip():
            duration = float(result.stdout.strip())
    except Exception:
        pass  # ffprobe not available or failed — non-fatal

    return {
        "valid": True, "path": str(p), "size_bytes": size,
        "duration_seconds": duration, "error": None,
    }





def check_ffmpeg_installed() -> bool:
    """Check that ffmpeg and ffprobe are available on PATH."""
    import shutil
    return (
        shutil.which("ffmpeg") is not None
        and shutil.which("ffprobe") is not None
    )


def estimate_movie_reel_cost(
    num_variants: int = 3,
    use_gpt_fallback: bool = False,
) -> dict:
    """
    Estimate API cost for a movie-only reel pipeline run.

    Breakdown:
      - GPT-4o: script generation × N
      - ElevenLabs: TTS narration × N
      - ffmpeg: local clip extraction + stitching ($0.00)
      - Remotion: local render ($0.00)
    """
    # GPT-4o costs (approximate)
    gpt_fallback = 0.02 if use_gpt_fallback else 0.0
    gpt_script_gen = num_variants * 0.01
    gpt_total = gpt_fallback + gpt_script_gen

    # ElevenLabs TTS (~180 chars per variant script based on 26-39 words)
    tts_cost = num_variants * 180 / 1000 * ELEVENLABS_COST_PER_1K_CHARS

    total = gpt_total + tts_cost

    return {
        "gpt4o_total": round(gpt_total, 4),
        "gpt4o_frame_ranking_fallback": round(gpt_fallback, 4),
        "gpt4o_scripts": round(gpt_script_gen, 4),
        "elevenlabs_tts": round(tts_cost, 4),
        "ffmpeg_extraction": 0.0,
        "remotion_render": 0.0,
        "total_usd": round(total, 4),
        "breakdown": (
            f"GPT-4o: ${gpt_total:.2f} + "
            f"ElevenLabs TTS ({num_variants}×): ${tts_cost:.2f} + "
            f"ffmpeg extraction: $0.00 + "
            f"Remotion render: $0.00"
        ),
    }

