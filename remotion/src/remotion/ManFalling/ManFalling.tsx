import {
  AbsoluteFill,
  Img,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
  spring,
  staticFile,
} from "remotion";
import React from "react";

export const ManFalling: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Timing constants (assuming 60fps)
  const WALK_DURATION = 120; // 2 seconds
  const SLIP_START = WALK_DURATION;
  const SLIP_DURATION = 30; // 0.5 seconds
  const FALL_START = SLIP_START + SLIP_DURATION;
  const FALL_DURATION = 90; // 1.5 seconds
  const IMPACT_START = FALL_START + FALL_DURATION;

  // Phase 1: Walking (Subtle sway and zoom)
  const walkSway = Math.sin(frame * 0.1) * 10;
  const walkZoom = interpolate(frame, [0, WALK_DURATION], [1, 1.1], {
    extrapolateRight: "clamp",
  });

  // Phase 2: Slip (Sudden jerk/rotation)
  const slipRotation =
    spring({
      frame: frame - SLIP_START,
      fps,
      config: { stiffness: 200, damping: 10 },
    }) * -15; // TILT BACK

  // Phase 3: Fall (Fast zoom out/pan + blur)
  const fallProgress = interpolate(frame, [FALL_START, FALL_START + FALL_DURATION], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const fallY = interpolate(fallProgress, [0, 1], [0, 300]);
  const fallScale = interpolate(fallProgress, [0, 1], [1, 0.5]);
  const fallBlur = interpolate(fallProgress, [0, 1], [0, 10]);

  // Phase 4: Impact (Screen shake)
  const impactFrame = frame - IMPACT_START;
  const isImpact = frame >= IMPACT_START;

  const shakeX = isImpact ? Math.sin(impactFrame * 0.8) * 20 * Math.exp(-impactFrame * 0.1) : 0;
  const shakeY = isImpact ? Math.cos(impactFrame * 0.9) * 20 * Math.exp(-impactFrame * 0.1) : 0;

  // Combine transforms based on phases
  let rotation = 0;
  let scale = 1;
  let translateY = 0;
  let blur = 0;

  if (frame < SLIP_START) {
    rotation = walkSway * 0.1; // Subtle sway rotation
    scale = walkZoom;
  } else if (frame < FALL_START) {
    rotation = slipRotation;
    scale = 1.1; // Hold zoom
  } else {
    rotation = slipRotation + (frame - FALL_START) * 2; // Spin while falling
    scale = fallScale;
    translateY = fallY;
    blur = fallBlur;
  }

  // Override transform for impact shake to be additive if needed,
  // currently just applying the final state of fall + shake
  if (isImpact) {
    scale = 0.5;
    translateY = 300;
    blur = 0; // Clear up on impact? Or keep blurry? Let's clear for impact "thud" visuals if we had dust.
    // For now just stop the movement.
    rotation = -90; // Lying down
  }

  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <AbsoluteFill
        style={{
          transform: `
            translate(${shakeX}px, ${translateY + shakeY}px)
            rotate(${rotation}deg)
            scale(${scale})
          `,
          filter: `blur(${blur}px)`,
        }}
      >
        <Img
          src={staticFile("man-falling.png")}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
