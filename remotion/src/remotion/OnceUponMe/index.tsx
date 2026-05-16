import React from "react";
import {
  useCurrentFrame,
  useVideoConfig,
  interpolate,
  spring,
  Img,
  staticFile,
  Easing,
} from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { loadFont as loadPlayfair } from "@remotion/google-fonts/PlayfairDisplay";
import { loadFont as loadCormorant } from "@remotion/google-fonts/CormorantGaramond";

const { fontFamily: playfairFamily } = loadPlayfair("normal", {
  weights: ["400", "600"],
  subsets: ["latin"],
});

const { fontFamily: cormorantFamily } = loadCormorant("normal", {
  weights: ["300", "400", "600"],
  subsets: ["latin"],
});

// ─── Panel 1: "No templates, every story is unique" ─────────────────────

const TextPanel: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const line1 = "No templates,";
  const line2 = "every story is unique";

  // Line 1 animation — blur deblur + slide up
  const line1Progress = spring({
    frame,
    fps,
    config: { damping: 22, stiffness: 90 },
  });

  const line1TranslateY = interpolate(line1Progress, [0, 1], [60, 0]);
  const line1Opacity = interpolate(line1Progress, [0, 1], [0, 1]);
  const line1Blur = interpolate(line1Progress, [0, 1], [16, 0]);

  // Line 2 animation — staggered after line 1
  const line2Progress = spring({
    frame,
    fps,
    delay: 12,
    config: { damping: 22, stiffness: 90 },
  });

  const line2TranslateY = interpolate(line2Progress, [0, 1], [60, 0]);
  const line2Opacity = interpolate(line2Progress, [0, 1], [0, 1]);
  const line2Blur = interpolate(line2Progress, [0, 1], [16, 0]);

  // Subtle accent line below text
  const lineWidth = interpolate(frame, [30, 55], [0, 180], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });
  const lineOpacity = interpolate(frame, [28, 40], [0, 0.6], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        alignItems: "center",
        background:
          "linear-gradient(175deg, #FFFFFF 0%, #F8F8F8 35%, #F0F0F0 60%, #FAFAFA 85%, #FFFFFF 100%)",
      }}
    >
      {/* Line 1 */}
      <div
        style={{
          fontFamily: playfairFamily,
          fontSize: 68,
          fontWeight: 600,
          color: "#2D2D2D",
          opacity: line1Opacity,
          transform: `translateY(${line1TranslateY}px)`,
          filter: `blur(${line1Blur}px)`,
          letterSpacing: "0.02em",
          textAlign: "center",
          lineHeight: 1.2,
        }}
      >
        {line1}
      </div>

      {/* Line 2 */}
      <div
        style={{
          fontFamily: playfairFamily,
          fontSize: 68,
          fontWeight: 600,
          color: "#2D2D2D",
          opacity: line2Opacity,
          transform: `translateY(${line2TranslateY}px)`,
          filter: `blur(${line2Blur}px)`,
          letterSpacing: "0.02em",
          textAlign: "center",
          lineHeight: 1.2,
          marginTop: 12,
        }}
      >
        {line2}
      </div>

      {/* Subtle white-grey accent line */}
      <div
        style={{
          width: lineWidth,
          height: 2.5,
          background: "linear-gradient(90deg, transparent, #BBBBBB, transparent)",
          marginTop: 50,
          opacity: lineOpacity,
          borderRadius: 2,
        }}
      />
    </div>
  );
};

// ─── Panel 2: Logo Reveal + "Once Upon Me" ──────────────────────────────

const LogoPanel: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Logo: fade in with scale + deblur
  const logoSpring = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 80 },
  });

  const logoScale = interpolate(logoSpring, [0, 1], [0.7, 1]);
  const logoOpacity = interpolate(logoSpring, [0, 1], [0, 1]);
  const logoBlur = interpolate(logoSpring, [0, 1], [20, 0]);

  // Soft glow behind logo — fades in a bit later
  const glowOpacity = interpolate(frame, [8, 30], [0, 0.5], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });

  // Brand text: "Once Upon Me" — blur + slide-up, delayed
  const textProgress = spring({
    frame,
    fps,
    delay: 22,
    config: { damping: 20, stiffness: 90 },
  });

  const textTranslateY = interpolate(textProgress, [0, 1], [45, 0]);
  const textOpacity = interpolate(textProgress, [0, 1], [0, 1]);
  const textBlur = interpolate(textProgress, [0, 1], [12, 0]);

  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        alignItems: "center",
        background:
          "linear-gradient(175deg, #FFFFFF 0%, #F8F8F8 35%, #F0F0F0 60%, #FAFAFA 85%, #FFFFFF 100%)",
      }}
    >
      {/* Logo container */}
      <div style={{ position: "relative", display: "inline-block" }}>
        {/* Soft radial glow behind logo */}
        <div
          style={{
            position: "absolute",
            top: "50%",
            left: "50%",
            width: 500,
            height: 500,
            transform: "translate(-50%, -50%)",
            background: "radial-gradient(circle, rgba(200,200,200,0.4) 0%, transparent 70%)",
            opacity: glowOpacity,
            borderRadius: "50%",
          }}
        />

        {/* Logo */}
        <Img
          src={staticFile("onceuponme.png")}
          style={{
            width: 340,
            height: 340,
            transform: `scale(${logoScale})`,
            opacity: logoOpacity,
            filter: `blur(${logoBlur}px)`,
            position: "relative",
          }}
        />
      </div>

      {/* Brand name — "Once Upon Me" */}
      <div
        style={{
          fontFamily: cormorantFamily,
          fontSize: 60,
          fontWeight: 600,
          color: "#2D2D2D",
          marginTop: 48,
          opacity: textOpacity,
          transform: `translateY(${textTranslateY}px)`,
          filter: `blur(${textBlur}px)`,
          letterSpacing: "0.15em",
          textTransform: "uppercase",
        }}
      >
        Once Upon Me
      </div>
    </div>
  );
};

// ─── Main Composition ──────────────────────────────────────────────────

export const OnceUponMe: React.FC = () => {
  const PANEL_1_DURATION = 90; // 3 seconds at 30fps
  const PANEL_2_DURATION = 90; // 3 seconds at 30fps
  const TRANSITION_DURATION = 15; // 0.5 second fade

  return (
    <TransitionSeries>
      <TransitionSeries.Sequence durationInFrames={PANEL_1_DURATION}>
        <TextPanel />
      </TransitionSeries.Sequence>
      <TransitionSeries.Transition
        presentation={fade()}
        timing={linearTiming({ durationInFrames: TRANSITION_DURATION })}
      />
      <TransitionSeries.Sequence durationInFrames={PANEL_2_DURATION}>
        <LogoPanel />
      </TransitionSeries.Sequence>
    </TransitionSeries>
  );
};
