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

// ─── Animated Gradient Background ────────────────────────────────────────

const AnimatedGradientBg: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  // Slowly rotate the gradient angle over time for a living, premium feel
  const gradientAngle = interpolate(frame, [0, durationInFrames], [170, 195], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.sin),
  });

  // Subtle shimmer — shift the midpoint slightly
  const midStop = interpolate(frame, [0, durationInFrames], [32, 42], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.sin),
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
        background: `linear-gradient(${gradientAngle}deg, #FFFFFF 0%, #F6F6F6 ${midStop}%, #EDEDED 58%, #F8F8F8 82%, #FFFFFF 100%)`,
      }}
    >
      {children}
    </div>
  );
};

// ─── Panel 1: "create their story today" ─────────────────────────────────

const TextPanel: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const line1 = "Create Their";
  const line2 = "Movie Today";

  // Line 1 animation — blur → deblur + slide up (spring-driven)
  const line1Progress = spring({
    frame,
    fps,
    config: { damping: 22, stiffness: 90 },
  });

  const line1TranslateY = interpolate(line1Progress, [0, 1], [60, 0]);
  const line1Opacity = interpolate(line1Progress, [0, 1], [0, 1]);
  const line1Blur = interpolate(line1Progress, [0, 1], [18, 0]);

  // Line 2 animation — staggered after line 1
  const line2Progress = spring({
    frame,
    fps,
    delay: 14,
    config: { damping: 22, stiffness: 90 },
  });

  const line2TranslateY = interpolate(line2Progress, [0, 1], [60, 0]);
  const line2Opacity = interpolate(line2Progress, [0, 1], [0, 1]);
  const line2Blur = interpolate(line2Progress, [0, 1], [18, 0]);

  // Subtle accent line below text
  const lineWidth = interpolate(frame, [32, 58], [0, 200], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });
  const lineOpacity = interpolate(frame, [30, 44], [0, 0.55], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AnimatedGradientBg>
      {/* Line 1 */}
      <div
        style={{
          fontFamily: playfairFamily,
          fontSize: 72,
          fontWeight: 600,
          color: "#2A2A2A",
          opacity: line1Opacity,
          transform: `translateY(${line1TranslateY}px)`,
          filter: `blur(${line1Blur}px)`,
          letterSpacing: "0.03em",
          textAlign: "center",
          lineHeight: 1.25,
        }}
      >
        {line1}
      </div>

      {/* Line 2 */}
      <div
        style={{
          fontFamily: playfairFamily,
          fontSize: 72,
          fontWeight: 600,
          color: "#2A2A2A",
          opacity: line2Opacity,
          transform: `translateY(${line2TranslateY}px)`,
          filter: `blur(${line2Blur}px)`,
          letterSpacing: "0.03em",
          textAlign: "center",
          lineHeight: 1.25,
          marginTop: 14,
        }}
      >
        {line2}
      </div>

      {/* Subtle accent line */}
      <div
        style={{
          width: lineWidth,
          height: 2.5,
          background: "linear-gradient(90deg, transparent, #BBBBBB, transparent)",
          marginTop: 56,
          opacity: lineOpacity,
          borderRadius: 2,
        }}
      />
    </AnimatedGradientBg>
  );
};

// ─── Panel 2: Logo Reveal + onceuponme.co ────────────────────────────────

const LogoPanel: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Logo: fade in with scale + deblur
  const logoSpring = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 80 },
  });

  const logoScale = interpolate(logoSpring, [0, 1], [0.65, 1]);
  const logoOpacity = interpolate(logoSpring, [0, 1], [0, 1]);
  const logoBlur = interpolate(logoSpring, [0, 1], [22, 0]);

  // Soft glow behind logo — fades in a bit later
  const glowOpacity = interpolate(frame, [8, 30], [0, 0.45], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });

  // Website text: "onceuponme.co" — blur + slide-up, delayed
  const textProgress = spring({
    frame,
    fps,
    delay: 24,
    config: { damping: 20, stiffness: 90 },
  });

  const textTranslateY = interpolate(textProgress, [0, 1], [40, 0]);
  const textOpacity = interpolate(textProgress, [0, 1], [0, 1]);
  const textBlur = interpolate(textProgress, [0, 1], [14, 0]);

  return (
    <AnimatedGradientBg>
      {/* Logo container */}
      <div style={{ position: "relative", display: "inline-block" }}>
        {/* Soft radial glow behind logo */}
        <div
          style={{
            position: "absolute",
            top: "50%",
            left: "50%",
            width: 520,
            height: 520,
            transform: "translate(-50%, -50%)",
            background: "radial-gradient(circle, rgba(200,200,200,0.35) 0%, transparent 70%)",
            opacity: glowOpacity,
            borderRadius: "50%",
          }}
        />

        {/* Logo */}
        <Img
          src={staticFile("onceuponme.png")}
          style={{
            width: 360,
            height: 360,
            transform: `scale(${logoScale})`,
            opacity: logoOpacity,
            filter: `blur(${logoBlur}px)`,
            position: "relative",
          }}
        />
      </div>

      {/* Website URL — "onceuponme.co" */}
      <div
        style={{
          fontFamily: cormorantFamily,
          fontSize: 52,
          fontWeight: 400,
          color: "#3A3A3A",
          marginTop: 52,
          opacity: textOpacity,
          transform: `translateY(${textTranslateY}px)`,
          filter: `blur(${textBlur}px)`,
          letterSpacing: "0.12em",
          textTransform: "lowercase",
        }}
      >
        onceuponme.co
      </div>
    </AnimatedGradientBg>
  );
};

// ─── Main Composition ────────────────────────────────────────────────────

export const OnceUponMe2: React.FC = () => {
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
