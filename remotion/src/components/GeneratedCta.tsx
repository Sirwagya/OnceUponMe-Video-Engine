import { AbsoluteFill, useCurrentFrame, interpolate } from "remotion";

type GeneratedCtaProps = {
  ctaLine1: string;
  ctaLine2: string;
};

export const GeneratedCta = ({ ctaLine1, ctaLine2 }: GeneratedCtaProps) => {
  const frame = useCurrentFrame();

  const opacity1 = interpolate(frame, [0, 15], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const opacity2 = interpolate(frame, [30, 50], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const translateY1 = interpolate(frame, [0, 15], [16, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const translateY2 = interpolate(frame, [30, 50], [12, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill
      style={{
        justifyContent: "center",
        alignItems: "center",
        backgroundColor: "black",
        padding: "0 56px",
      }}
    >
      <div
        style={{
          opacity: opacity1,
          transform: `translateY(${translateY1}px)`,
          fontSize: 48,
          fontWeight: 700,
          color: "#ffffff",
          textAlign: "center",
          lineHeight: 1.15,
          maxWidth: 620,
          textShadow: "0 8px 28px rgba(0, 0, 0, 0.45)",
        }}
      >
        {ctaLine1}
      </div>

      <div
        style={{
          opacity: opacity2,
          transform: `translateY(${translateY2}px)`,
          marginTop: 20,
          fontSize: 32,
          fontWeight: 500,
          color: "rgba(255, 255, 255, 0.92)",
          textAlign: "center",
          lineHeight: 1.25,
          maxWidth: 620,
        }}
      >
        {ctaLine2}
      </div>
    </AbsoluteFill>
  );
};
