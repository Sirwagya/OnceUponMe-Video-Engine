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
  weights: ["400", "600", "700"],
  subsets: ["latin"],
});

const { fontFamily: cormorantFamily } = loadCormorant("normal", {
  weights: ["300", "400", "600"],
  subsets: ["latin"],
});

// ─── Animated Gradient Background ──────────────────────────────────────

const AnimatedGradientBg: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  // Slowly rotate the gradient angle for a living, premium feel
  const gradientAngle = interpolate(frame, [0, durationInFrames], [168, 198], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.sin),
  });

  // Subtle shimmer — shift the midpoint slightly
  const midStop = interpolate(frame, [0, durationInFrames], [30, 44], {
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
        background: `linear-gradient(${gradientAngle}deg, #FFFFFF 0%, #F6F6F6 ${midStop}%, #ECECEC 56%, #F7F7F7 80%, #FFFFFF 100%)`,
      }}
    >
      {children}
    </div>
  );
};

// ─── Shared: Animated accent line ──────────────────────────────────────

const AccentLine: React.FC<{ startFrame?: number }> = ({ startFrame = 30 }) => {
  const frame = useCurrentFrame();

  const lineWidth = interpolate(frame, [startFrame, startFrame + 28], [0, 200], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });
  const lineOpacity = interpolate(frame, [startFrame - 2, startFrame + 14], [0, 0.5], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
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
  );
};

// ─── Panel 1: "Only 12 movies made each month" ──────────────────────────

const Panel1: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const line2 = "Made Each Month";

  // Line 1 — blur + slide-up
  const line1Progress = spring({
    frame,
    fps,
    config: { damping: 22, stiffness: 85 },
  });

  const line1TranslateY = interpolate(line1Progress, [0, 1], [65, 0]);
  const line1Opacity = interpolate(line1Progress, [0, 1], [0, 1]);
  const line1Blur = interpolate(line1Progress, [0, 1], [20, 0]);

  // Line 2 — staggered
  const line2Progress = spring({
    frame,
    fps,
    delay: 14,
    config: { damping: 22, stiffness: 85 },
  });

  const line2TranslateY = interpolate(line2Progress, [0, 1], [65, 0]);
  const line2Opacity = interpolate(line2Progress, [0, 1], [0, 1]);
  const line2Blur = interpolate(line2Progress, [0, 1], [20, 0]);

  // "12" number highlight — subtle golden accent
  const numberGlow = interpolate(frame, [20, 50], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });

  return (
    <AnimatedGradientBg>
      {/* Line 1 — "Only 12 Movies" with number emphasis */}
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
        Only{" "}
        <span
          style={{
            fontWeight: 700,
            color: interpolate(numberGlow, [0, 1], [0, 1]) ? "#1A1A1A" : "#2A2A2A",
            textShadow: `0 0 ${interpolate(numberGlow, [0, 1], [0, 30])}px rgba(180,160,120,${interpolate(numberGlow, [0, 1], [0, 0.25])})`,
          }}
        >
          12
        </span>{" "}
        Movies
      </div>

      {/* Line 2 — "Made Each Month" */}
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

      <AccentLine startFrame={32} />
    </AnimatedGradientBg>
  );
};

// ─── Panel 2: "Create theirs before spots fill up" ──────────────────────

const Panel2: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const line1 = "Create Theirs Before";
  const line2 = "Spots Fill Up";

  // Line 1 — blur + slide-up
  const line1Progress = spring({
    frame,
    fps,
    config: { damping: 22, stiffness: 85 },
  });

  const line1TranslateY = interpolate(line1Progress, [0, 1], [65, 0]);
  const line1Opacity = interpolate(line1Progress, [0, 1], [0, 1]);
  const line1Blur = interpolate(line1Progress, [0, 1], [20, 0]);

  // Line 2 — staggered
  const line2Progress = spring({
    frame,
    fps,
    delay: 14,
    config: { damping: 22, stiffness: 85 },
  });

  const line2TranslateY = interpolate(line2Progress, [0, 1], [65, 0]);
  const line2Opacity = interpolate(line2Progress, [0, 1], [0, 1]);
  const line2Blur = interpolate(line2Progress, [0, 1], [20, 0]);

  // Urgency pulse on "Spots Fill Up"
  const pulseScale = interpolate(frame, [40, 52, 60], [1, 1.04, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.sin),
  });

  return (
    <AnimatedGradientBg>
      {/* Line 1 */}
      <div
        style={{
          fontFamily: playfairFamily,
          fontSize: 68,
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

      {/* Line 2 — with urgency pulse */}
      <div
        style={{
          fontFamily: playfairFamily,
          fontSize: 68,
          fontWeight: 700,
          color: "#1E1E1E",
          opacity: line2Opacity,
          transform: `translateY(${line2TranslateY}px) scale(${pulseScale})`,
          filter: `blur(${line2Blur}px)`,
          letterSpacing: "0.03em",
          textAlign: "center",
          lineHeight: 1.25,
          marginTop: 14,
        }}
      >
        {line2}
      </div>

      <AccentLine startFrame={32} />
    </AnimatedGradientBg>
  );
};

// ─── Panel 3: Logo Reveal + onceuponme.co ───────────────────────────────

const LogoRevealPanel: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Logo: fade in with scale + deblur
  const logoSpring = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 75 },
  });

  const logoScale = interpolate(logoSpring, [0, 1], [0.6, 1]);
  const logoOpacity = interpolate(logoSpring, [0, 1], [0, 1]);
  const logoBlur = interpolate(logoSpring, [0, 1], [24, 0]);

  // Soft radial glow — fades in after logo settles
  const glowOpacity = interpolate(frame, [10, 35], [0, 0.5], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });

  // Outer ring pulse
  const ringScale = interpolate(frame, [5, 40], [0.5, 1.1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });
  const ringOpacity = interpolate(frame, [5, 25, 55], [0, 0.35, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Website text: "onceuponme.co" — blur + slide-up, delayed
  const textProgress = spring({
    frame,
    fps,
    delay: 26,
    config: { damping: 20, stiffness: 90 },
  });

  const textTranslateY = interpolate(textProgress, [0, 1], [40, 0]);
  const textOpacity = interpolate(textProgress, [0, 1], [0, 1]);
  const textBlur = interpolate(textProgress, [0, 1], [14, 0]);

  // Subtle divider line between logo and text
  const dividerWidth = interpolate(frame, [30, 55], [0, 120], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });
  const dividerOpacity = interpolate(frame, [28, 42], [0, 0.4], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AnimatedGradientBg>
      {/* Logo container */}
      <div style={{ position: "relative", display: "inline-block" }}>
        {/* Expanding ring pulse */}
        <div
          style={{
            position: "absolute",
            top: "50%",
            left: "50%",
            width: 420,
            height: 420,
            transform: `translate(-50%, -50%) scale(${ringScale})`,
            border: "1.5px solid rgba(180,180,180,0.3)",
            opacity: ringOpacity,
            borderRadius: "50%",
          }}
        />

        {/* Soft radial glow behind logo */}
        <div
          style={{
            position: "absolute",
            top: "50%",
            left: "50%",
            width: 550,
            height: 550,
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

      {/* Subtle divider */}
      <div
        style={{
          width: dividerWidth,
          height: 1.5,
          background: "linear-gradient(90deg, transparent, rgba(160,160,160,0.5), transparent)",
          marginTop: 44,
          opacity: dividerOpacity,
          borderRadius: 2,
        }}
      />

      {/* Website URL — "onceuponme.co" */}
      <div
        style={{
          fontFamily: cormorantFamily,
          fontSize: 50,
          fontWeight: 400,
          color: "#3A3A3A",
          marginTop: 32,
          opacity: textOpacity,
          transform: `translateY(${textTranslateY}px)`,
          filter: `blur(${textBlur}px)`,
          letterSpacing: "0.14em",
          textTransform: "lowercase",
        }}
      >
        onceuponme.co
      </div>
    </AnimatedGradientBg>
  );
};

// ─── Main Composition ───────────────────────────────────────────────────

export const OnceUponMe3: React.FC = () => {
  const PANEL_DURATION = 90; // 3 seconds at 30fps
  const TRANSITION_DURATION = 15; // 0.5 second fade

  return (
    <TransitionSeries>
      {/* Panel 1: "Only 12 movies made each month" */}
      <TransitionSeries.Sequence durationInFrames={PANEL_DURATION}>
        <Panel1 />
      </TransitionSeries.Sequence>

      <TransitionSeries.Transition
        presentation={fade()}
        timing={linearTiming({ durationInFrames: TRANSITION_DURATION })}
      />

      {/* Panel 2: "Create theirs before spots fill up" */}
      <TransitionSeries.Sequence durationInFrames={PANEL_DURATION}>
        <Panel2 />
      </TransitionSeries.Sequence>

      <TransitionSeries.Transition
        presentation={fade()}
        timing={linearTiming({ durationInFrames: TRANSITION_DURATION })}
      />

      {/* Panel 3: Logo reveal + onceuponme.co */}
      <TransitionSeries.Sequence durationInFrames={PANEL_DURATION}>
        <LogoRevealPanel />
      </TransitionSeries.Sequence>
    </TransitionSeries>
  );
};
