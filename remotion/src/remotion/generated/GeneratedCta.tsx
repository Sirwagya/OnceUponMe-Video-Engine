import React from "react";
import { AbsoluteFill, Sequence, interpolate, spring, useCurrentFrame } from "remotion";

export type GeneratedCtaProps = {
  line1: string;
  line2: string;
};

export const GeneratedCta: React.FC<GeneratedCtaProps> = ({ line1, line2 }) => {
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
            fontFamily: '\"Playfair Display\", \"Times New Roman\", serif',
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
            fontFamily: '\"Helvetica Neue\", Arial, sans-serif',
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
