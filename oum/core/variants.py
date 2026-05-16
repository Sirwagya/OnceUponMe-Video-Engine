"""
Variant Generator
==================
Generates 3-4 storytelling variants from movie analysis + child analysis.

Each variant defines a unique combination of hook, energy, pace, and
transformation style for a 15-second movie reel. Variants map to
specific movie moments identified in the analysis stage.

Usage:
    from oum.core.variants import generate_variants
    variants = generate_variants(movie_analysis, child_analysis, num_variants=3)

Environment Variables:
    GEMINI_API_KEY - Gemini API key for Gemini 1.5 Pro
"""

import json
import os
import sys
import time
from dataclasses import dataclass, asdict
from pathlib import Path

from google import genai
from google.genai import types

from oum.utils.helpers import get_logger, extract_json_from_text


@dataclass
class Variant:
    """A single storytelling variant for a movie reel."""

    id: str                             # "v1", "v2", etc.
    hook: str                           # "emotional", "exciting", "mysterious", "funny"
    energy: str                         # "low", "medium", "high"
    pace: str                           # "slow", "medium", "fast"
    transformation: str                 # "magic dissolve", "sparkle burst", "page turn", "zoom warp"
    tone_keywords: list[str]
    source_moment: dict                 # which movie moment this variant is based on
    reference_frame_indices: list[int]  # which extracted frames to use

    def to_dict(self) -> dict:
        return asdict(self)


VARIANT_SYSTEM_PROMPT = """You are a creative director for OnceUponMe, a company that creates
personalized children's content where kids become heroes of famous movies.

Given analysis of a movie and a child, generate {num_variants} DISTINCT storytelling
variants for 15-second vertical reels (720x1280).

RULES:
- Each variant MUST use a DIFFERENT movie moment from the best_reel_moments
- Each variant MUST have a DIFFERENT hook × energy × pace combination
- Each variant should feel emotionally distinct from the others
- The child is ALWAYS the hero — never an observer
- Content must be age-appropriate and magical

Return a JSON object:
{{
  "variants": [
    {{
      "id": "v1",
      "hook": "<one of: emotional, exciting, mysterious, funny>",
      "energy": "<one of: low, medium, high>",
      "pace": "<one of: slow, medium, fast>",
      "transformation": "<one of: magic dissolve, sparkle burst, page turn, zoom warp>",
      "tone_keywords": ["<keyword1>", "<keyword2>", "<keyword3>"],
      "source_moment": {{
        "description": "<which movie moment this is based on>",
        "timestamp": <approximate seconds in the movie>
      }},
      "reference_frame_indices": [<frame_index1>, <frame_index2>]
    }}
  ]
}}

Hooks explained:
- emotional: pull at heartstrings, parent-child connection
- exciting: high energy, adventure, action
- mysterious: wonder, magic, discovery
- funny: playful, lighthearted, silly

Transformations explained:
- magic dissolve: dreamy crossfade between child and movie world
- sparkle burst: particle explosion transition
- page turn: storybook page flip effect
- zoom warp: dramatic zoom into the movie scene

Return ONLY valid JSON."""


def generate_variants(
    movie_analysis: MovieAnalysis,
    child_analysis: ChildAnalysis,
    num_variants: int = 3,
) -> list[Variant]:
    """
    Generate storytelling variants for movie reels.

    Uses GPT-4o to create 3-4 distinct variant definitions based on the
    movie analysis and child analysis. Each variant maps to a different
    movie moment and uses a unique hook/energy/pace combination.

    Args:
        movie_analysis: Structured movie analysis (MovieAnalysis dataclass).
        child_analysis: Structured child analysis (ChildAnalysis dataclass).
        num_variants: Number of variants to generate (3 or 4).

    Returns:
        List of Variant dataclasses.

    Raises:
        ValueError: If response cannot be parsed or is invalid.
        RuntimeError: If the OpenAI API call fails.
    """
    logger = get_logger("oum_pipeline.variant_generator")
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable is not set")

    num_variants = max(2, min(4, num_variants))
    client = genai.Client(api_key=api_key)

    user_prompt = f"""MOVIE ANALYSIS:
{json.dumps(movie_analysis.to_dict(), indent=2)}

CHILD ANALYSIS:
{json.dumps(child_analysis.to_dict(), indent=2)}

Generate {num_variants} distinct storytelling variants for this movie + child combination.
Return ONLY valid JSON."""

    logger.info("Generating %d variants for '%s'...", num_variants, movie_analysis.title)

    logger.info("Generating %d variants for '%s'...", num_variants, movie_analysis.title)

    # Validate and build Variant objects within the retry loop
    valid_hooks = {"emotional", "exciting", "mysterious", "funny"}
    valid_energies = {"low", "medium", "high"}
    valid_paces = {"slow", "medium", "fast"}
    valid_transforms = {"magic dissolve", "sparkle burst", "page turn", "zoom warp"}

    max_retries = 3
    final_variants = []

    for attempt in range(1, max_retries + 1):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=VARIANT_SYSTEM_PROMPT.format(num_variants=num_variants),
                    temperature=0.7 + (attempt * 0.1),
                    max_output_tokens=4096,
                    response_mime_type="application/json",
                )
            )
            
            if not response or not response.text:
                raise ValueError("Gemini returned empty response")

            raw_content = response.text
            parsed = extract_json_from_text(raw_content)
            raw_variants = parsed.get("variants", [])
            
            if not raw_variants or len(raw_variants) < 2:
                raise ValueError(f"Insufficient variants returned ({len(raw_variants)})")

            variants = []
            seen_combos = set()
            
            for i, rv in enumerate(raw_variants[:num_variants]):
                hook = rv.get("hook", "exciting")
                energy = rv.get("energy", "medium")
                pace = rv.get("pace", "medium")

                # Clamp to valid values
                if hook not in valid_hooks: hook = "exciting"
                if energy not in valid_energies: energy = "medium"
                if pace not in valid_paces: pace = "medium"

                transform = rv.get("transformation", "magic dissolve")
                if transform not in valid_transforms: transform = "magic dissolve"

                # Enforce unique combos
                combo = (hook, energy, pace)
                if combo in seen_combos:
                    for alt_hook in valid_hooks:
                        for alt_energy in valid_energies:
                            alt_combo = (alt_hook, alt_energy, pace)
                            if alt_combo not in seen_combos:
                                hook, energy = alt_hook, alt_energy
                                combo = alt_combo
                                break
                        else:
                            continue
                        break

                seen_combos.add(combo)

                variants.append(Variant(
                    id=f"v{i + 1}",
                    hook=hook,
                    energy=energy,
                    pace=pace,
                    transformation=transform,
                    tone_keywords=rv.get("tone_keywords", []),
                    source_moment=rv.get("source_moment", {}),
                    reference_frame_indices=rv.get("reference_frame_indices", []),
                ))

            # Quality Control Validation: Ensure diversity
            unique_hooks = set(v.hook for v in variants)
            if len(unique_hooks) < 2:
                raise ValueError(f"Variants lack diversity (Hooks: {unique_hooks}). Need at least 2 unique hooks.")
                
            diversity_score = len(unique_hooks) + len(set(v.energy for v in variants)) + len(set(v.transformation for v in variants))
            if diversity_score < 5:
                 logger.warning("Variant diversity score %d is low, but proceeding if hooks are unique", diversity_score)

            final_variants = variants
            break  # Success, exit retry loop

        except Exception as e:
            if attempt < max_retries:
                wait = 2 ** attempt
                logger.warning("Generation/validation error (attempt %d/%d), retrying in %ds: %s", attempt, max_retries, wait, e)
                time.sleep(wait)
            else:
                raise RuntimeError(f"Variant generation failed after {max_retries} retries: {e}")

    logger.info("Generated %d variants: %s", len(final_variants), [v.id for v in final_variants])
    return final_variants
