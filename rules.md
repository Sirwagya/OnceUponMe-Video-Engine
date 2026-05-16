You are working inside the OnceUponMe Video Engine — Remotion layer.

You MUST strictly follow these constraints.

CONTEXT

This repository runs a frame-controlled Movie Reel pipeline.

The video timeline is fixed:

0.0–3.5s → child clip
3.5–6.5s → transition clip
6.5–14.5s → movie clip
14.5–18.0s → CTA

The CTA is the final branding scene.
It is rendered using Remotion.
It must be deterministic, minimal, and consistent.
It will be composed inside a larger Remotion timeline.

TASK

Implement the CTA by creating a Remotion component:

remotion/src/components/GeneratedCta.tsx

This component renders the last 3.5 seconds of the video.

INPUT

Line 1: "{cta_line_1}"
Line 2: "{cta_line_2}"

These come from a validated script segment.

HARD CONSTRAINTS

FILE SYSTEM RULES

You may only create or overwrite:

remotion/src/components/GeneratedCta.tsx

FORBIDDEN

- modifying any other file
- renaming files or folders
- editing existing components
- touching config files

IMPORT RULES

You may only import:

import { AbsoluteFill, useCurrentFrame, interpolate } from "remotion";

DO NOT USE

- additional Remotion APIs
- external libraries
- CSS frameworks

REMOTION REQUIREMENTS

- useCurrentFrame() to drive animation
- frame-based animation only
- interpolate() for smooth transitions
- deterministic rendering

DO NOT

- use setTimeout / setInterval
- use CSS animations or transitions
- use randomness
- depend on runtime state or side effects

TIMING RULES

- total duration: about 105 frames at 30fps
- line 1 appears first
- line 2 appears after about 30 frames

DESIGN RULES

- cinematic
- minimal
- premium
- clean
- centered
- max 2 text elements
- no images or media

ANIMATION RULES

- use interpolate() for opacity
- implement smooth fade-in
- slight upward motion is optional

FORBIDDEN

- complex animations
- randomness
- physics-heavy motion
- multiple animation systems

TEXT RULES

- use exact provided text
- do not modify wording
- do not add new text

SAFETY GUARANTEE

This task must preserve:

- deterministic rendering
- strict layout consistency
- compatibility with Remotion composition
- frame-driven animation behavior

FINAL PRINCIPLE

This is not a generic React component.
This is a frame-driven Remotion animation.
