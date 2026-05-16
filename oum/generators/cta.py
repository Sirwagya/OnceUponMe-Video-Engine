"""
AI CTA scene generator for the OnceUponMe movie reel pipeline.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from google import genai
from google.genai import types

from oum.utils.helpers import get_logger


SUPPORTED_REMOTION_APIS = {
    "AbsoluteFill",
    "Sequence",
    "interpolate",
    "spring",
    "useCurrentFrame",
}

BLOCKED_TOKENS = (
    "OffthreadVideo",
    "Audio",
    "Img",
    "random(",
    "Math.random",
    "fetch(",
    "axios",
    "window.",
    "document.",
    "useEffect",
    "staticFile",
    "svg",
    "canvas",
)


DEFAULT_COMPONENT_CODE = """import React from "react";
import {AbsoluteFill, Sequence, interpolate, spring, useCurrentFrame} from "remotion";

export type GeneratedCtaProps = {
  line1: string;
  line2: string;
};

export const GeneratedCta: React.FC<GeneratedCtaProps> = ({line1, line2}) => {
  const frame = useCurrentFrame();
  const line1Opacity = interpolate(frame, [0, 18], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const line1TranslateY = interpolate(frame, [0, 18], [28, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const line2Spring = spring({
    frame: Math.max(0, frame - 30),
    fps: 30,
    config: {
      damping: 14,
      stiffness: 110,
    },
  });
  const line2Opacity = interpolate(frame, [30, 54], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill
      style={{
        background:
          "radial-gradient(circle at top, rgba(97, 122, 255, 0.16) 0%, rgba(5, 7, 16, 0.98) 55%, rgba(2, 3, 10, 1) 100%)",
        justifyContent: "center",
        alignItems: "center",
        padding: "0 64px",
      }}
    >
      <div
        style={{
          position: "absolute",
          width: 520,
          height: 520,
          borderRadius: "50%",
          background: "radial-gradient(circle, rgba(116, 152, 255, 0.24) 0%, transparent 68%)",
          filter: "blur(24px)",
          opacity: 0.85,
        }}
      />
      <Sequence>
        <div
          style={{
            opacity: line1Opacity,
            transform: `translateY(${line1TranslateY}px)`,
            color: "#F7F5EF",
            fontFamily: '\\"Playfair Display\\", \\"Times New Roman\\", serif',
            fontSize: 58,
            fontWeight: 700,
            lineHeight: 1.18,
            textAlign: "center",
            textShadow: "0 10px 30px rgba(0, 0, 0, 0.45)",
            maxWidth: 620,
          }}
        >
          {line1}
        </div>
      </Sequence>
      <Sequence from={30}>
        <div
          style={{
            marginTop: 28,
            opacity: line2Opacity,
            transform: `scale(${0.96 + line2Spring * 0.04})`,
            color: "rgba(255, 255, 255, 0.88)",
            fontFamily: '\\"Helvetica Neue\\", Arial, sans-serif',
            fontSize: 28,
            fontWeight: 600,
            lineHeight: 1.3,
            textAlign: "center",
            letterSpacing: "0.06em",
            textTransform: "uppercase",
          }}
        >
          {line2}
        </div>
      </Sequence>
    </AbsoluteFill>
  );
};
"""


def _strip_code_fences(text: str) -> str:
    match = re.search(r"```(?:tsx|jsx|typescript|javascript)?\s*(.*?)```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def _build_codegen_messages(prompt: str) -> tuple[str, str]:
    return (
        "You generate clean Remotion TSX components. "
        "Return only valid TSX code, no markdown. "
        "The file must export `GeneratedCta` and `GeneratedCtaProps`. "
        "Use only React and Remotion imports. "
        "Do not import project-local files. "
        "The component must accept props { line1: string; line2: string }. "
        "Use a 30fps timing model for a 3.5 second outro. "
        "Use exactly two text elements: one for line1 and one for line2. "
        "Do not add random layout elements, media, or extra dependencies.",
        f"{prompt}\n\n"
        "Return a complete TSX file that starts with imports and exports "
        "`GeneratedCta` as a named export."
    )


def _count_line_bindings(code: str) -> tuple[int, int]:
    return code.count("{line1}"), code.count("{line2}")


def _validate_generated_code(code: str) -> str | None:
    if "export const GeneratedCta" not in code:
        return "missing GeneratedCta export"
    if "GeneratedCtaProps" not in code:
        return "missing GeneratedCtaProps export"
    if "from \"remotion\"" not in code or "from \"react\"" not in code:
        return "missing required imports"

    import_lines = [line.strip() for line in code.splitlines() if line.strip().startswith("import ")]
    if len(import_lines) != 2:
        return "unexpected import count"
    for line in import_lines:
        if "from \"react\"" not in line and "from \"remotion\"" not in line:
            return "contains external dependencies"

    if any(token in code for token in BLOCKED_TOKENS):
        return "contains unsupported API or layout element"

    remotion_import_match = re.search(r'import\s*\{([^}]*)\}\s*from\s*"remotion"', code, re.DOTALL)
    if not remotion_import_match:
        return "missing structured remotion import"
    imported_apis = {
        part.strip()
        for part in remotion_import_match.group(1).replace("\n", " ").split(",")
        if part.strip()
    }
    if not imported_apis.issubset(SUPPORTED_REMOTION_APIS):
        return "uses unsupported Remotion APIs"

    line1_refs, line2_refs = _count_line_bindings(code)
    if line1_refs != 1 or line2_refs != 1:
        return "must render exactly two text bindings"

    if code.count("<div") > 3:
        return "layout is more complex than allowed"

    return None


def generate_cta_component(
    cta_prompt: str,
    output_path: str | Path,
) -> dict:
    """
    Generate a Remotion CTA component file from the prompt.

    Falls back to a deterministic cinematic CTA if AI code generation fails.
    """
    logger = get_logger("oum_pipeline.cta_scene_generator")
    output_file = Path(output_path).expanduser().resolve()
    output_file.parent.mkdir(parents=True, exist_ok=True)

    api_key = os.environ.get("GEMINI_API_KEY")
    model = os.environ.get("CTA_CODEGEN_MODEL", "gemini-2.5-flash")

    component_code = DEFAULT_COMPONENT_CODE
    provider = "fallback-template"

    if api_key:
        try:
            client = genai.Client(api_key=api_key)
            system_instruction, user_prompt = _build_codegen_messages(cta_prompt)
            response = client.models.generate_content(
                model=model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.35,
                    max_output_tokens=1400,
                )
            )
            raw_content = response.text if response and response.text else ""
            candidate_code = _strip_code_fences(raw_content)
            rejection_reason = _validate_generated_code(candidate_code)
            if rejection_reason is None:
                component_code = candidate_code
                provider = model
            else:
                logger.warning(
                    "CTA codegen returned invalid code (%s), using fallback template",
                    rejection_reason,
                )
        except Exception as exc:
            logger.warning("CTA codegen failed, using fallback template: %s", exc)
    else:
        logger.warning("GEMINI_API_KEY not set for CTA codegen, using fallback template")

    output_file.write_text(component_code, encoding="utf-8")
    return {
        "provider": provider,
        "component_path": str(output_file),
        "component_code": component_code,
    }
