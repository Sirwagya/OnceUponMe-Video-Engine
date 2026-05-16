import React from "react";
import {
  AbsoluteFill,
  Audio,
  OffthreadVideo,
  Sequence,
  interpolate,
  useCurrentFrame,
  spring,
  useVideoConfig,
  Easing,
  staticFile,
  Img,
} from "remotion";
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

const BrandCloseSegment: React.FC<{
  line1: string;
  line2: string;
}> = ({ line1, line2 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const logoProgress = spring({
    frame,
    fps,
    config: { damping: 16, stiffness: 80 },
  });

  const logoScale = interpolate(logoProgress, [0, 1], [0.7, 1]);
  const logoOpacity = interpolate(logoProgress, [0, 1], [0, 1]);
  const logoBlur = interpolate(logoProgress, [0, 1], [16, 0]);

  const ctaOpacity = interpolate(frame, [30, 45], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const ctaTranslateY = interpolate(frame, [30, 45], [20, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });

  return (
    <AbsoluteFill
      style={{
        background: "linear-gradient(175deg, #FFFFFF 0%, #F8F8F8 35%, #F0F0F0 60%, #FAFAFA 100%)",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <Img
        src={staticFile("onceuponme.png")}
        style={{
          width: 240,
          height: 240,
          transform: `scale(${logoScale})`,
          opacity: logoOpacity,
          filter: `blur(${logoBlur}px)`,
        }}
      />
      <div
        style={{
          fontFamily: cormorantFamily,
          fontSize: 48,
          fontWeight: 600,
          color: "#2D2D2D",
          marginTop: 32,
          opacity: logoOpacity,
          letterSpacing: "0.15em",
          textTransform: "uppercase",
          textAlign: "center",
          textWrap: "balance" as any,
          padding: "0 40px",
        }}
      >
        {line1}
      </div>
      <div
        style={{
          fontFamily: playfairFamily,
          fontSize: 28,
          fontWeight: 400,
          color: "#888888",
          marginTop: 24,
          opacity: ctaOpacity,
          transform: `translateY(${ctaTranslateY}px)`,
          textAlign: "center",
          textWrap: "balance" as any,
          padding: "0 40px",
        }}
      >
        {line2}
      </div>
    </AbsoluteFill>
  );
};

export type MovieReelProps = {
  introClip: string;
  transitionClip: string;
  movieClips: string[];
  audioIntro: string;
  audioTransition: string;
  audioMovie: string;
  audioCta: string;
  introDurationFrames: number;
  transitionDurationFrames: number;
  movieDurationFrames: number;
  ctaDurationFrames: number;
  script: {
    intro_segment: string;
    transition_segment: string;
    movie_segment: string;
    cta_segment: string;
    full_narration: string;
    transition_phrase: string;
  };
  ctaComponent: string;
  childName: string;
};

// These are only used as fallback defaults for the Remotion Studio preview
export const durationInFrames = 705;
export const fps = 30;
export const width = 720;
export const height = 1280;

const videoStyle: React.CSSProperties = {
  width: "100%",
  height: "100%",
  objectFit: "cover",
};

const overlayShell: React.CSSProperties = {
  position: "absolute",
  left: 0,
  right: 0,
  bottom: 200,
  display: "flex",
  justifyContent: "center",
  padding: "0 40px",
  pointerEvents: "none",
};

const UnifiedSubtitle: React.FC<{ text: string; durationInFrames: number }> = ({
  text,
  durationInFrames,
}) => {
  const frame = useCurrentFrame();

  // Split text into chunks of 4 words
  const words = text.split(" ").filter((w) => w.trim() !== "");
  const wordsPerChunk = 4;
  const chunks: string[] = [];
  for (let i = 0; i < words.length; i += wordsPerChunk) {
    chunks.push(words.slice(i, i + wordsPerChunk).join(" "));
  }

  // Determine which chunk to show based on the current frame
  const numChunks = chunks.length || 1;
  const framesPerChunk = durationInFrames / numChunks;
  const currentChunkIndex = Math.min(Math.floor(frame / framesPerChunk), numChunks - 1);

  const currentText = chunks[currentChunkIndex] || "";

  return (
    <div style={overlayShell}>
      <div
        style={{
          maxWidth: 620,
          opacity: 1,
          color: "#FFFFFF",
          fontFamily: playfairFamily,
          fontSize: 36,
          fontWeight: 600,
          lineHeight: 1.3,
          textAlign: "center",
          textShadow: "0 4px 18px rgba(0, 0, 0, 0.8)",
        }}
      >
        {currentText}
      </div>
    </div>
  );
};

export const MovieReel: React.FC<MovieReelProps> = ({
  introClip,
  transitionClip,
  movieClips,

  audioIntro,
  audioTransition,
  audioMovie,
  audioCta,

  introDurationFrames = 150,
  transitionDurationFrames = 120,
  movieDurationFrames = 330,
  ctaDurationFrames = 105,

  script,
  ctaComponent,
  childName,
}) => {
  const ctaLines = script.cta_segment
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);

  const ctaLine1 =
    ctaLines[0] || (childName ? `This is ${childName}'s story...` : "This is their story...");
  const ctaLine2 = ctaLines[1] || "A story only OnceUponMe could tell.";

  // Compute dynamic sequence offsets
  const transitionFrom = introDurationFrames;
  const movieFrom = transitionFrom + transitionDurationFrames;
  const ctaFrom = movieFrom + movieDurationFrames;

  return (
    <AbsoluteFill style={{ backgroundColor: "#000000" }}>
      <Sequence durationInFrames={introDurationFrames}>
        {audioIntro ? <Audio src={audioIntro} /> : null}
        <AbsoluteFill>
          <OffthreadVideo src={introClip} style={videoStyle} muted />
          <AbsoluteFill
            style={{
              background:
                "linear-gradient(180deg, rgba(5, 8, 16, 0.22) 0%, rgba(5, 8, 16, 0.08) 50%, rgba(5, 8, 16, 0.42) 100%)",
            }}
          />
          <Sequence durationInFrames={introDurationFrames}>
            <UnifiedSubtitle text={script.intro_segment} durationInFrames={introDurationFrames} />
          </Sequence>
        </AbsoluteFill>
      </Sequence>

      <Sequence from={transitionFrom} durationInFrames={transitionDurationFrames}>
        {audioTransition ? <Audio src={audioTransition} /> : null}
        <AbsoluteFill>
          <OffthreadVideo
            src={transitionClip}
            style={{
              ...videoStyle,
              objectPosition: "70% 50%",
            }}
            muted
          />
          <AbsoluteFill
            style={{
              background:
                "linear-gradient(180deg, rgba(6, 6, 10, 0.14) 0%, rgba(6, 6, 10, 0.08) 45%, rgba(6, 6, 10, 0.28) 100%)",
            }}
          />
          {script.transition_phrase || script.transition_segment ? (
            <UnifiedSubtitle
              text={script.transition_phrase || script.transition_segment}
              durationInFrames={transitionDurationFrames}
            />
          ) : null}
        </AbsoluteFill>
      </Sequence>

      {/* Movie clips — dynamically distributed across movieDurationFrames */}
      <Sequence from={movieFrom} durationInFrames={movieDurationFrames}>
        {audioMovie ? <Audio src={audioMovie} /> : null}
        <AbsoluteFill>
          {movieClips && movieClips.length > 0
            ? movieClips.map((clip, index) => {
                const clipCount = movieClips.length;
                const perClipFrames = Math.floor(movieDurationFrames / clipCount);
                const thisDuration =
                  index === clipCount - 1
                    ? movieDurationFrames - perClipFrames * (clipCount - 1)
                    : perClipFrames;
                const startFrame = index * perClipFrames;
                return (
                  <Sequence key={index} from={startFrame} durationInFrames={thisDuration}>
                    <OffthreadVideo src={clip} style={videoStyle} muted />
                  </Sequence>
                );
              })
            : null}
          <AbsoluteFill
            style={{
              background:
                "linear-gradient(180deg, rgba(7, 8, 14, 0.08) 0%, rgba(7, 8, 14, 0) 55%, rgba(7, 8, 14, 0.32) 100%)",
            }}
          />

          <UnifiedSubtitle
            text={
              script.movie_segment ||
              (childName ? `${childName} in a OnceUponMe moment.` : "OnceUponMe story moment.")
            }
            durationInFrames={movieDurationFrames}
          />
        </AbsoluteFill>
      </Sequence>

      <Sequence from={ctaFrom} durationInFrames={ctaDurationFrames}>
        {audioCta ? <Audio src={audioCta} /> : null}
        <AbsoluteFill>
          <BrandCloseSegment line1={ctaLine1} line2={ctaLine2} />
        </AbsoluteFill>
      </Sequence>
    </AbsoluteFill>
  );
};
