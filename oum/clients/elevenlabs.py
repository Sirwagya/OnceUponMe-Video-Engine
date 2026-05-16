"""
ElevenLabs TTS Client
======================
Generates narration audio using the ElevenLabs text-to-speech API.

Used in the movie reel pipeline to create voiceover audio for each
variant's script, mixed into the final stitched video.

Usage:
    from oum.clients.elevenlabs import generate_narration_audio
    path = generate_narration_audio("Hello world", "output/narration.mp3")

Environment Variables:
    ELEVEN_API_KEY      - ElevenLabs API key (primary)
    ELEVENLABS_API_KEY  - ElevenLabs API key (fallback)
    ELEVEN_VOICE        - Voice name or ID (default: "Rachel")
    ELEVEN_MODEL        - Model ID (default: "eleven_multilingual_v2")
"""

import os
import time
from pathlib import Path

from oum.utils.helpers import get_logger, validate_output_file


def _get_api_key() -> str:
    """Get the ElevenLabs API key from environment variables."""
    key = os.environ.get("ELEVEN_API_KEY") or os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise ValueError(
            "ElevenLabs API key not set. "
            "Set ELEVEN_API_KEY or ELEVENLABS_API_KEY environment variable."
        )
    return key


def generate_narration_audio(
    text: str,
    output_path: str | Path,
    voice: str | None = None,
    model_id: str | None = None,
    max_retries: int = 3,
) -> Path:
    """
    Generate TTS audio using the ElevenLabs API.

    Converts narration text to spoken audio and saves as an MP3 file.

    Args:
        text: The narration text to convert to speech.
        output_path: Where to save the generated audio file.
        voice: Voice name or ID. Uses ELEVEN_VOICE env var or "Rachel" default.
        model_id: ElevenLabs model ID. Uses ELEVEN_MODEL env var or
                  "eleven_multilingual_v2" default.
        max_retries: Maximum number of API retry attempts.

    Returns:
        Path to the generated audio file.

    Raises:
        ValueError: If API key not set or text is empty.
        RuntimeError: If the ElevenLabs API call fails after retries.
    """
    try:
        from elevenlabs.client import ElevenLabs
    except ImportError:
        raise RuntimeError(
            "elevenlabs package not installed. "
            "Install with: pip install elevenlabs"
        )

    logger = get_logger("oum_pipeline.elevenlabs")
    api_key = _get_api_key()

    if not text or not text.strip():
        raise ValueError("Empty narration text provided to ElevenLabs TTS")

    voice = voice or os.environ.get("ELEVEN_VOICE", "21m00Tcm4TlvDq8ikWAM")  # Rachel
    model_id = model_id or os.environ.get("ELEVEN_MODEL", "eleven_multilingual_v2")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    client = ElevenLabs(api_key=api_key)

    logger.info("Generating TTS narration (%d chars, voice=%s)...", len(text), voice)

    for attempt in range(1, max_retries + 1):
        try:
            audio = client.text_to_speech.convert(
                voice_id=voice,
                text=text,
                model_id=model_id,
                output_format="mp3_44100_128",
            )

            # Write audio chunks to file
            with open(output_path, "wb") as f:
                for chunk in audio:
                    if chunk:
                        f.write(chunk)

            # Validate output
            check = validate_output_file(str(output_path), min_size_bytes=5_000)
            if check["valid"]:
                logger.info("TTS audio saved: %s (%d bytes)", output_path, check["size_bytes"])
                return output_path
            else:
                logger.warning(
                    "TTS output invalid (attempt %d/%d): %s",
                    attempt, max_retries, check["error"],
                )
                if attempt >= max_retries:
                    raise RuntimeError(f"ElevenLabs TTS output invalid: {check['error']}")

        except RuntimeError:
            raise
        except Exception as e:
            if attempt < max_retries:
                wait = 2 ** attempt
                logger.warning(
                    "ElevenLabs error (attempt %d/%d), retrying in %ds: %s",
                    attempt, max_retries, wait, e,
                )
                time.sleep(wait)
            else:
                raise RuntimeError(
                    f"ElevenLabs TTS failed after {max_retries} retries: {e}"
                )

    # Should not reach here, but satisfy type checker
    raise RuntimeError("ElevenLabs TTS failed unexpectedly")


def generate_narration_batch(
    scripts: list[dict],
    voice: str | None = None,
    model_id: str | None = None,
) -> list[Path]:
    """
    Generate TTS audio for multiple scripts sequentially.

    Args:
        scripts: List of dicts with keys:
            - variant_id: str
            - text: str (narration text)
            - output_path: str | Path (where to save audio)
        voice: Voice name/ID (applies to all).
        model_id: ElevenLabs model ID (applies to all).

    Returns:
        List of paths to successfully generated audio files.
    """
    logger = get_logger("oum_pipeline.elevenlabs")
    results: list[Path] = []

    for script in scripts:
        try:
            path = generate_narration_audio(
                text=script["text"],
                output_path=script["output_path"],
                voice=voice,
                model_id=model_id,
            )
            results.append(path)
        except Exception as e:
            logger.error(
                "TTS failed for variant %s: %s",
                script.get("variant_id", "?"), e,
            )
            # Continue with other scripts — don't abort the batch

    logger.info("Batch TTS complete: %d/%d succeeded", len(results), len(scripts))
    return results
