"""
Script Generator
=================
Generates timeline-aligned narration scripts for movie reel variants.

Each script is broken into explicit timeline segments so narration
and Remotion overlays stay synchronized.

Pipeline mode: **movie-only** — all visuals come from the movie file.
The script is product-marketing copy, NOT storytelling.

Usage:
    from oum.generators.script import generate_reel_script
    script = generate_reel_script(movie_analysis, child_name, variant)

Environment Variables:
    GEMINI_API_KEY - Gemini API key for Gemini 1.5 Pro
"""

import os
import random
import time
from dataclasses import dataclass, asdict

from google import genai
from google.genai import types

from oum.utils.helpers import get_logger, extract_json_from_text
from oum.core.variants import Variant


BANNED_PHRASES = (
    "battle",
    "saved",
    "victory",
    "entered a world",
    "transported",
    "went into a movie",
    "stepped into a world",
    "magical world",
    "another world",
    "taken to",
    "whisked away",
)

TRANSFORMATION_CUES = (
    "became",
    "become",
    "version",
    "stepped into",
    "step into",
    "story",
    "your own",
    "cinematic",
    "changed",
    "transformed",
    "moment",
    "part of",
    "there you were",
    "faded",
    "fades",
)

ALLOWED_TRANSITION_PHRASES = (
    "...you became the calm, cinematic version of yourself.",
    "...you step into your own story, and everything shifts.",
    "...you don't just watch the moment; you become it, gently.",
    "...and suddenly, everything feels like it was meant for you.",
    "...the screen fades, and you feel something new beginning.",
    "...that's when the story starts feeling like it belongs to you.",
)

INTRO_MIN_WORDS = 10
INTRO_MAX_WORDS = 16
TRANSITION_MIN_WORDS = 8
TRANSITION_MAX_WORDS = 12
MOVIE_MIN_WORDS = 18
MOVIE_MAX_WORDS = 30
CTA_MIN_WORDS = 10
CTA_MAX_WORDS = 16


@dataclass
class MovieAnalysis:
    """Lightweight movie analysis — constructed without GPT Vision."""

    title: str
    genre: str
    themes: list[str]
    key_characters: list[str]
    iconic_scenes: list[dict]
    emotional_tone: str
    color_palette: list[str]
    setting_description: str
    best_reel_moments: list[dict]

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ReelScript:
    """A generated narration script for a single reel variant."""

    variant_id: str
    intro_segment: str
    transition_segment: str
    movie_segment: str
    cta_segment: str
    cta_prompt: str
    full_narration: str
    transition_phrase: str
    word_count: int
    estimated_duration_seconds: float

    def to_dict(self) -> dict:
        return asdict(self)


SCRIPT_SYSTEM_PROMPT = """You are writing a 20-23 second narration for a cinematic vertical video ad.

This is a PRODUCT MARKETING video for OnceUponMe — a service that creates personalized cinematic experiences where real children are placed into famous movie scenes.

The video has EXACTLY 4 timeline segments:

1. Intro (0-5s) -> slow curiosity-driven build
2. Transition (5-9s) -> emotional transformation moment
3. Movie clip (9-18s) -> immersive experience description
4. CTA (18-23s) -> premium product close

---

STRICT RULES:

- Use "you" or "your" — speak DIRECTLY to the viewer/parent
- DO NOT tell a story — SELL an experience
- DO NOT describe what happens in the movie scene
- Never use the words "hero", "battle", "saved", or "victory"
- DO NOT use phrases like:
  "entered a world", "transported", "went into a movie",
  "stepped into a world", "magical world", "another world"
- The transition MUST describe IDENTITY TRANSFORMATION — the real child becoming the cinematic version of themselves
- Prefer flowing, connected phrases over short punchy lines
- Use longer sentences with smooth emotional progression

---

SEGMENT RULES:

1. intro_segment:
- Exactly 10-16 words
- calm, curious, and gradual
- uses "you" or "your"
- NOT specific to a particular child
- creates anticipation with a soft build

2. transition_segment:
- Choose ONE phrase from the allowed transition pool
- Do NOT create a new phrase
- Do NOT modify wording
- This describes the REAL CHILD → STYLIZED VERSION moment

3. movie_segment:
- Exactly 18-30 words
- 1-2 flowing sentences
- describe the EXPERIENCE and FEELING, not what's visible
- emotional, immersive, sensory
- NO storytelling arc or conclusion

4. cta_segment:
- 10-16 words total
- Exactly 2 lines separated by a newline
- Line 1: emotional + personal (include child name)
- Line 2: brand reference — must include OnceUponMe
- Example: "See {child_name} in a new light.\\nOnly with OnceUponMe."

---

OUTPUT FORMAT (STRICT JSON):

{{
  "intro_segment": "...",
  "transition_segment": "...",
  "movie_segment": "...",
  "cta_segment": "Line 1\\nLine 2",
  "cta_prompt": "...",
  "full_narration": "...",
  "transition_phrase": "..."
}}"""


HOOK_DESCRIPTIONS = {
    "emotional": "pull at heartstrings, parent-child bond, wonder",
    "exciting": "high energy, adventure, can't-look-away action",
    "mysterious": "magical discovery, wonder, gentle suspense",
    "funny": "playful surprise, lighthearted, joyful",
}


def _sanitize_prompt_context(text: str) -> str:
    """Strip validator-banned phrasing from model input context."""
    sanitized = text
    replacements = {
        "heroism": "wonder",
        "heroic": "cinematic",
        "hero": "lead",
        "battle": "big moment",
        "saved": "changed",
        "victory": "breakthrough",
    }
    for old, new in replacements.items():
        sanitized = sanitized.replace(old, new).replace(old.title(), new.title())
    return sanitized


def generate_reel_script(
    movie_analysis: MovieAnalysis,
    child_name: str,
    variant: Variant,
    used_transition_phrases: set[str] | None = None,
) -> ReelScript:
    """
    Generate a timeline-aligned narration script for a movie reel variant.

    Uses GPT-4o to create short, punchy product-marketing narration tailored
    to the variant's hook style, energy level, and pace.

    Args:
        movie_analysis: Structured movie analysis.
        child_name: The child's name (required, used in CTA).
        variant: The variant configuration to generate a script for.
        used_transition_phrases: Optional set of transition phrases already
            used in the current run. When provided, generation will prefer
            a different phrase from the allowed pool.

    Returns:
        ReelScript dataclass with timeline segments, CTA prompt,
        transition_phrase, and metadata.

    Raises:
        ValueError: If response cannot be parsed or word count is wrong.
        RuntimeError: If the OpenAI API call fails.
    """
    logger = get_logger("oum_pipeline.script_generator")
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable is not set")

    client = genai.Client(api_key=api_key)

    moment_desc = _sanitize_prompt_context(
        variant.source_moment.get("description", "an iconic movie moment")
    )
    segment_start = int(round(float(variant.source_moment.get("segment_start", variant.source_moment.get("timestamp", 0)))))
    segment_end = int(round(float(variant.source_moment.get("segment_end", segment_start + 8))))
    frame_context = _sanitize_prompt_context(
        variant.source_moment.get(
            "frame_context",
            "a cinematic, emotionally resonant moment",
        )
    )

    system_prompt = SCRIPT_SYSTEM_PROMPT

    remaining_transition_phrases = [
        phrase for phrase in ALLOWED_TRANSITION_PHRASES
        if not used_transition_phrases or phrase not in used_transition_phrases
    ]
    allowed_transition_phrases = remaining_transition_phrases or list(ALLOWED_TRANSITION_PHRASES)

    user_prompt = f"""MOVIE: {movie_analysis.title} ({movie_analysis.genre})
Themes: {', '.join(movie_analysis.themes)}
Setting: {_sanitize_prompt_context(movie_analysis.setting_description)}

CHILD NAME: {child_name}

VARIANT: {variant.id}
Hook: {variant.hook} | Energy: {variant.energy} | Pace: {variant.pace}
Movie moment: {moment_desc}
Selected segment: {{"segment_start": {segment_start}, "segment_end": {segment_end}, "frame_context": "{frame_context}"}}
Tone keywords: {', '.join(variant.tone_keywords or [HOOK_DESCRIPTIONS.get(variant.hook, "cinematic")])}

Write product-marketing narration that:
- Hooks the viewer with curiosity in the intro
- Uses the transition to show identity transformation
- Describes the cinematic EXPERIENCE (not visuals)
- Closes with a strong OnceUponMe product pitch

For the transition_segment:
  - Choose ONE phrase from the allowed transition pool
  - Do NOT create a new phrase
  - Do NOT modify wording

Allowed transition pool:
{chr(10).join(f"- {phrase}" for phrase in allowed_transition_phrases)}

Return ONLY valid JSON."""

    logger.info("Generating script for variant %s (hook=%s, energy=%s)...", variant.id, variant.hook, variant.energy)

    max_retries = 3
    script = None

    for attempt in range(1, max_retries + 1):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                )
            )

            if not response or not response.text:
                raise ValueError("Gemini returned empty response")

            raw_content = response.text
            parsed = extract_json_from_text(raw_content)

            intro_segment = parsed.get("intro_segment", "").strip()
            transition_segment = parsed.get("transition_segment", "").strip()
            movie_segment = parsed.get("movie_segment", "").strip()
            cta_segment = parsed.get("cta_segment", "").strip()
            transition_phrase = transition_segment

            if not all([intro_segment, transition_segment, movie_segment, cta_segment]):
                raise ValueError("One or more required script segments were empty")

            cta_lines = [line.strip() for line in cta_segment.splitlines() if line.strip()]
            if len(cta_lines) != 2:
                raise ValueError("CTA segment must contain exactly 2 non-empty lines")

            intro_segment, transition_segment, movie_segment, cta_lines = _normalize_script_segments(
                child_name=child_name,
                intro_segment=intro_segment,
                transition_segment=transition_segment,
                movie_segment=movie_segment,
                cta_lines=cta_lines,
                allowed_transition_phrases=allowed_transition_phrases,
            )
            transition_phrase = transition_segment

            cta_prompt = _build_cta_prompt(child_name)
            full_narration = _build_full_narration(
                intro_segment=intro_segment,
                transition_segment=transition_segment,
                movie_segment=movie_segment,
                cta_segment="\n".join(cta_lines),
            )
            timing_profile = _estimate_timing_profile(
                intro_segment=intro_segment,
                transition_segment=transition_segment,
                movie_segment=movie_segment,
                cta_segment="\n".join(cta_lines),
            )
            _validate_script_segments(
                child_name=child_name,
                intro_segment=intro_segment,
                transition_segment=transition_segment,
                movie_segment=movie_segment,
                cta_lines=cta_lines,
                transition_phrase=transition_phrase,
                full_narration=full_narration,
                timing_profile=timing_profile,
            )

            if used_transition_phrases is not None and transition_segment in used_transition_phrases:
                raise ValueError("Transition segment repeated within the current run")

            word_count = len(full_narration.replace("\n", " ").split())
            estimated_duration = round(sum(timing_profile.values()), 1)

            script = ReelScript(
                variant_id=variant.id,
                intro_segment=intro_segment,
                transition_segment=transition_segment,
                movie_segment=movie_segment,
                cta_segment="\n".join(cta_lines),
                cta_prompt=cta_prompt,
                full_narration=full_narration,
                transition_phrase=transition_phrase,
                word_count=word_count,
                estimated_duration_seconds=estimated_duration,
            )
            break  # Success

        except Exception as e:
            if attempt < max_retries:
                wait = 2 ** attempt
                logger.warning("Script generation/validation error (attempt %d/%d), retrying in %ds: %s", attempt, max_retries, wait, e)
                time.sleep(wait)
            else:
                raise RuntimeError(f"Script generation failed after {max_retries} retries: {e}")

    if not script:
        raise RuntimeError("Script generation exited without building script.")

    if used_transition_phrases is not None:
        used_transition_phrases.add(script.transition_segment)

    logger.info(
        "Script for %s: %d words (~%.1fs) | Intro: '%s'",
        variant.id,
        script.word_count,
        script.estimated_duration_seconds,
        script.intro_segment[:50],
    )

    return script


def _build_cta_prompt(child_name: str) -> str:
    """Build the AI prompt used to generate the Remotion CTA scene."""
    return (
        "Create a cinematic branding outro using Remotion.\n\n"
        f'Text:\nLine 1: "{child_name}\'s movie moment..."\nLine 2: "Only at OnceUponMe."\n\n'
        "Style:\n"
        "- premium, cinematic, minimal\n"
        "- dark gradient background\n"
        "- soft glow lighting\n\n"
        "Animation:\n"
        "- Line 1 fades in with upward motion\n"
        "- Line 2 appears after 1 second delay\n"
        "- subtle spring scaling\n"
        "- smooth transitions only\n\n"
        "Timing:\n"
        "- total duration: 4 seconds\n\n"
        "Typography:\n"
        "- centered\n"
        "- bold\n"
        "- high contrast\n\n"
        "IMPORTANT:\n"
        "- DO NOT change text\n"
        "- DO NOT add extra elements\n"
        "- keep layout clean and deterministic\n\n"
        "Return clean Remotion JSX code using:\n"
        "Sequence, interpolate, spring"
    )


def _build_full_narration(
    intro_segment: str,
    transition_segment: str,
    movie_segment: str,
    cta_segment: str,
) -> str:
    cta_text = " ".join(line.strip() for line in cta_segment.splitlines() if line.strip())
    return (
        f"{intro_segment}. "
        f"{transition_segment}. "
        f"{movie_segment}. "
        f"{cta_text}"
    )


def _estimate_segment_duration(text: str, *, words_per_second: float, pause_seconds: float = 0.0) -> float:
    words = len(text.replace("\n", " ").split())
    return round((words / words_per_second) + pause_seconds, 2)


def _estimate_timing_profile(
    intro_segment: str,
    transition_segment: str,
    movie_segment: str,
    cta_segment: str,
) -> dict[str, float]:
    return {
        "intro": _estimate_segment_duration(intro_segment, words_per_second=2.8, pause_seconds=0.35),
        "transition": _estimate_segment_duration(transition_segment, words_per_second=2.6, pause_seconds=0.35),
        "movie": _estimate_segment_duration(movie_segment, words_per_second=2.7, pause_seconds=0.4),
        "cta": _estimate_segment_duration(
            " ".join(line.strip() for line in cta_segment.splitlines() if line.strip()),
            words_per_second=2.8,
            pause_seconds=0.45,
        ),
    }


def _word_count(text: str) -> int:
    return len(text.replace("\n", " ").split())


def _trim_to_words(text: str, max_words: int) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text.strip()
    return " ".join(words[:max_words]).strip(" ,.;:-") + "."


def _expand_to_words(text: str, min_words: int, fillers: list[str]) -> str:
    expanded = text.strip()
    idx = 0
    while _word_count(expanded) < min_words and idx < len(fillers):
        expanded = f"{expanded} {fillers[idx]}".strip()
        idx += 1
    return expanded


def _enforce_word_range(text: str, min_words: int, max_words: int, fillers: list[str]) -> str:
    normalized = _trim_to_words(text, max_words)
    normalized = _expand_to_words(normalized, min_words, fillers)
    return _trim_to_words(normalized, max_words)


def _normalize_script_segments(
    child_name: str,
    intro_segment: str,
    transition_segment: str,
    movie_segment: str,
    cta_lines: list[str],
    allowed_transition_phrases: list[str],
) -> tuple[str, str, str, list[str]]:
    intro_segment = _enforce_word_range(
        intro_segment,
        INTRO_MIN_WORDS,
        INTRO_MAX_WORDS,
        [
            "as the feeling settles in.",
            "and your curiosity keeps building.",
        ],
    )

    if transition_segment not in ALLOWED_TRANSITION_PHRASES:
        transition_segment = random.choice(allowed_transition_phrases)
    transition_segment = _enforce_word_range(
        transition_segment,
        TRANSITION_MIN_WORDS,
        TRANSITION_MAX_WORDS,
        ["and it all feels deeply personal."],
    )
    if transition_segment not in ALLOWED_TRANSITION_PHRASES:
        transition_segment = random.choice(allowed_transition_phrases)

    movie_segment = _enforce_word_range(
        movie_segment,
        MOVIE_MIN_WORDS,
        MOVIE_MAX_WORDS,
        [
            "Each breath of the moment feels warmer and more alive.",
            "It stays with you, gentle and unforgettable.",
        ],
    )

    # Preserve the AI's natural 2-line split — process each line independently
    line1 = cta_lines[0].strip() if len(cta_lines) > 0 else ""
    line2 = cta_lines[1].strip() if len(cta_lines) > 1 else ""

    # Ensure Line 1 contains the child's name; fallback if missing or empty
    if not line1 or child_name.lower() not in line1.lower():
        line1 = f"See {child_name} in a new light."

    # Ensure Line 2 references OnceUponMe; fallback if missing or empty
    if not line2 or "onceuponme" not in line2.lower():
        line2 = "Only with OnceUponMe."

    # Trim each line individually if too long (keep sentences intact)
    line1 = _trim_to_words(line1, CTA_MAX_WORDS // 2 + 2)
    line2 = _trim_to_words(line2, CTA_MAX_WORDS // 2 + 2)

    cta_lines = [line1, line2]

    return intro_segment, transition_segment, movie_segment, cta_lines


def build_timing_profile(
    intro_segment: str,
    transition_segment: str,
    movie_segment: str,
    cta_segment: str,
) -> dict[str, float]:
    """Public timing helper shared with the pipeline manifest."""
    return _estimate_timing_profile(
        intro_segment=intro_segment,
        transition_segment=transition_segment,
        movie_segment=movie_segment,
        cta_segment=cta_segment,
    )


def _contains_banned_phrase(text: str) -> str | None:
    lowered = text.lower()
    for phrase in BANNED_PHRASES:
        if phrase in lowered:
            return phrase
    return None


def _validate_script_segments(
    child_name: str,
    intro_segment: str,
    transition_segment: str,
    movie_segment: str,
    cta_lines: list[str],
    transition_phrase: str,
    full_narration: str,
    timing_profile: dict[str, float],
) -> None:
    intro_word_count = len(intro_segment.split())
    transition_word_count = len(transition_segment.split())
    movie_word_count = len(movie_segment.split())

    if intro_word_count < INTRO_MIN_WORDS or intro_word_count > INTRO_MAX_WORDS:
        raise ValueError(f"Intro segment length out of bounds ({intro_word_count} words)")
    if transition_word_count < TRANSITION_MIN_WORDS or transition_word_count > TRANSITION_MAX_WORDS:
        raise ValueError(f"Transition segment length out of bounds ({transition_word_count} words)")
    if movie_word_count < MOVIE_MIN_WORDS:
        raise ValueError("Movie segment must be at least 18 words")
    if movie_word_count > MOVIE_MAX_WORDS:
        raise ValueError("Movie segment exceeds 30 words")

    cta_word_count = _word_count(" ".join(cta_lines))
    if cta_word_count < CTA_MIN_WORDS or cta_word_count > CTA_MAX_WORDS:
        raise ValueError(f"CTA segment length out of bounds ({cta_word_count} words)")

    banned = _contains_banned_phrase(full_narration)
    if banned:
        raise ValueError(f"Script contains banned phrase: {banned}")

    if child_name.lower() not in cta_lines[0].lower():
        raise ValueError("CTA first line must include the child name")
    if "onceuponme" not in cta_lines[1].lower():
        raise ValueError("CTA second line must include OnceUponMe")

    transformation_ok = any(cue in transition_segment.lower() for cue in TRANSFORMATION_CUES)
    if not transformation_ok:
        raise ValueError("Transition segment is missing a clear transformation cue")

    if transition_segment not in ALLOWED_TRANSITION_PHRASES:
        raise ValueError("Transition segment must match the allowed transition pool exactly")

    if transition_phrase.strip().lower() != transition_segment.strip().lower():
        raise ValueError("Transition phrase must match the transition segment")

    if not 3.0 <= timing_profile["intro"] <= 6.0:
        raise ValueError(f"Intro timing {timing_profile['intro']}s outside 3.0-6.0s window")
    if not 2.5 <= timing_profile["transition"] <= 5.0:
        raise ValueError(f"Transition timing {timing_profile['transition']}s outside 2.5-5.0s window")
    if not 6.0 <= timing_profile["movie"] <= 10.0:
        raise ValueError(f"Movie timing {timing_profile['movie']}s outside 6.0-10.0s window")
    if not 3.0 <= timing_profile["cta"] <= 5.5:
        raise ValueError(f"CTA timing {timing_profile['cta']}s outside 3.0-5.5s window")
