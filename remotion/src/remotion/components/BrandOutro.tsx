import React from "react";
import { AbsoluteFill, Img, interpolate, spring, useCurrentFrame } from "remotion";
import logoSrc from "../../../onceuponme/onceuponme.png";

type BrandOutroProps = {
  childName: string;
};

export const BrandOutro: React.FC<BrandOutroProps> = ({ childName }) => {
  const frame = useCurrentFrame();
  const resolvedLogoSrc = typeof logoSrc === "string" ? logoSrc : logoSrc.src;
  const opacity = interpolate(frame, [0, 18], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const scaleProgress = spring({
    frame,
    fps: 30,
    config: {
      damping: 14,
      stiffness: 120,
      mass: 0.9,
    },
  });

  return (
    <AbsoluteFill
      style={{
        background:
          "linear-gradient(175deg, #FFFFFF 0%, #F8F8F8 35%, #F0F0F0 60%, #FAFAFA 85%, #FFFFFF 100%)",
        justifyContent: "center",
        alignItems: "center",
        overflow: "hidden",
      }}
    >
      <div
        style={{
          position: "absolute",
          top: "50%",
          left: "50%",
          width: 460,
          height: 460,
          transform: "translate(-50%, -50%)",
          background: "radial-gradient(circle, rgba(200, 200, 200, 0.25) 0%, transparent 70%)",
          borderRadius: "50%",
          opacity: interpolate(frame, [4, 24], [0, 0.55], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          }),
        }}
      />
      <div
        style={{
          opacity,
          transform: `scale(${0.8 + scaleProgress * 0.2})`,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 22,
          padding: "0 56px",
          textAlign: "center",
        }}
      >
        <Img
          src={resolvedLogoSrc}
          style={{
            width: 240,
            height: 240,
            objectFit: "contain",
            filter: "drop-shadow(0 10px 24px rgba(0, 0, 0, 0.12))",
          }}
        />
        <div
          style={{
            fontFamily: '"Cormorant Garamond", "Times New Roman", serif',
            fontSize: 56,
            fontWeight: 600,
            letterSpacing: "0.18em",
            color: "#2D2D2D",
            textTransform: "uppercase",
          }}
        >
          OnceUponMe
        </div>
        {childName ? (
          <div
            style={{
              fontFamily: '"Avenir Next", "Helvetica Neue", sans-serif',
              fontSize: 30,
              fontWeight: 500,
              letterSpacing: 1.5,
              color: "rgba(58, 58, 58, 0.82)",
              textTransform: "uppercase",
            }}
          >
            {childName}
            {"'s Story"}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
