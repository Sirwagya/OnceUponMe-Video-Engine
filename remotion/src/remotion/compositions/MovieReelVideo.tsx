import React from "react";
import {
  AbsoluteFill,
  OffthreadVideo,
  Img,
  Sequence,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
  Easing,
  staticFile,
  Audio,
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

// ─── Types ─────────────────────────────────────────────────────────────────

export type MovieReelVideoProps = {
  start_time: number;
  end_time: number;
  variant: {
    id: string;
    hook: "emotional" | "exciting" | "mysterious" | "funny";
    energy: "low" | "medium" | "high";
    pace: "slow" | "medium" | "fast";
    transformation: string;
  };
  script: {
    narration: string;
    hookLine: string;
  };
  character_image: string;
  movie_frame_urls: string[];
  movie_video_url: string;
  audio_path: string;
  total_duration_seconds: number;
};

// ─── Helper: resolve static/remote URLs ────────────────────────────────────

const resolveUrl = (url: string): string => {
  if (!url) return "";
  if (url.startsWith("http")) return url;
  const cleaned = url.startsWith("staticFile:") ? url.replace("staticFile:", "") : url;
  return staticFile(cleaned);
};

// ─── Energy-based spring configs ───────────────────────────────────────────

const getSpringConfig = (energy: string) => {
  switch (energy) {
    case "high":
      return { damping: 10, stiffness: 200 };
    case "medium":
      return { damping: 18, stiffness: 120 };
    case "low":
    default:
      return { damping: 28, stiffness: 80 };
  }
};

// ─── Segment 1: HOOK (0–2s = frames 0–60) ──────────────────────────────────

const HookSegment: React.FC<{
  hookLine: string;
  movieFrameUrl: string;
  energy: string;
}> = ({ hookLine, movieFrameUrl, energy }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const springConfig = getSpringConfig(energy);

  const textProgress = spring({
    frame,
    fps,
    config: springConfig,
  });

  const textOpacity = interpolate(textProgress, [0, 1], [0, 1]);
  const textScale = interpolate(textProgress, [0, 1], [0.8, 1]);
  const textBlur = interpolate(textProgress, [0, 1], [12, 0]);

  // Slow zoom on background
  const bgScale = interpolate(frame, [0, 60], [1.1, 1.2], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const resolvedFrame = resolveUrl(movieFrameUrl);

  return (
    <AbsoluteFill>
      {/* Blurred movie frame background */}
      {resolvedFrame && (
        <>
          <Img
            src={resolvedFrame}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              filter: "blur(20px) brightness(0.4)",
              transform: `scale(${bgScale})`,
            }}
          />
          <Img
            src={resolvedFrame}
            style={{
              position: "absolute",
              top: "50%",
              left: "50%",
              transform: `translate(-50%, -50%) scale(${bgScale})`,
              width: "100%",
              objectFit: "contain",
              opacity: 0.3,
            }}
          />
        </>
      )}
      {/* Dark overlay for text readability */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(180deg, rgba(0,0,0,0.6) 0%, rgba(0,0,0,0.3) 50%, rgba(0,0,0,0.7) 100%)",
        }}
      />
      {/* Hook text */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "40px",
        }}
      >
        <div
          style={{
            fontFamily: playfairFamily,
            fontSize: 58,
            fontWeight: 700,
            color: "#FFFFFF",
            opacity: textOpacity,
            transform: `scale(${textScale})`,
            filter: `blur(${textBlur}px)`,
            textAlign: "center",
            lineHeight: 1.3,
            textShadow: "0 4px 20px rgba(0,0,0,0.5)",
          }}
        >
          {hookLine}
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ─── Segment 2: Child Character Reveal (2–5s = frames 60–150) ──────────────

const ChildRevealSegment: React.FC<{
  characterImageUrl: string;
  energy: string;
}> = ({ characterImageUrl, energy }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const springConfig = getSpringConfig(energy);

  const revealProgress = spring({
    frame,
    fps,
    config: springConfig,
  });

  const imageScale = interpolate(revealProgress, [0, 1], [0.6, 1]);
  const imageOpacity = interpolate(revealProgress, [0, 1], [0, 1]);
  const imageBlur = interpolate(revealProgress, [0, 1], [16, 0]);

  // Sparkle ring around character
  const ringSize = interpolate(frame, [0, 30], [100, 320], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });
  const ringOpacity = interpolate(frame, [0, 15, 60], [0, 0.6, 0.2], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const resolvedImg = resolveUrl(characterImageUrl);

  return (
    <AbsoluteFill
      style={{
        background: "linear-gradient(180deg, #1a0533 0%, #0d0221 50%, #1a0533 100%)",
      }}
    >
      {/* Sparkle ring effect */}
      <div
        style={{
          position: "absolute",
          top: "40%",
          left: "50%",
          width: ringSize,
          height: ringSize,
          transform: "translate(-50%, -50%)",
          borderRadius: "50%",
          border: "3px solid rgba(255, 215, 0, 0.4)",
          boxShadow: "0 0 40px rgba(255, 215, 0, 0.3), inset 0 0 40px rgba(255, 215, 0, 0.1)",
          opacity: ringOpacity,
        }}
      />

      {/* Character image */}
      {resolvedImg && (
        <Img
          src={resolvedImg}
          style={{
            position: "absolute",
            top: "10%",
            left: "50%",
            height: "70%",
            transform: `translateX(-50%) scale(${imageScale})`,
            objectFit: "contain",
            opacity: imageOpacity,
            filter: `blur(${imageBlur}px) drop-shadow(0 10px 30px rgba(0,0,0,0.5))`,
          }}
        />
      )}

      {/* "Your child is the hero" subtle text */}
      <div
        style={{
          position: "absolute",
          bottom: 100,
          width: "100%",
          textAlign: "center",
          fontFamily: cormorantFamily,
          fontSize: 32,
          fontWeight: 300,
          color: "rgba(255, 215, 0, 0.7)",
          opacity: interpolate(frame, [40, 60], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          }),
          letterSpacing: "0.15em",
          textTransform: "uppercase",
        }}
      >
        The Hero of This Story
      </div>
    </AbsoluteFill>
  );
};

// ─── Segment 3: Transformation (5–8s = frames 150–240) ─────────────────────

const TransformationSegment: React.FC<{
  transformation: string;
  characterImageUrl: string;
  movieFrameUrl: string;
  energy: string;
}> = ({ characterImageUrl, movieFrameUrl }) => {
  const frame = useCurrentFrame();

  const progress = interpolate(frame, [0, 90], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.quad),
  });

  const resolvedChar = resolveUrl(characterImageUrl);
  const resolvedMovie = resolveUrl(movieFrameUrl);

  // Character fading out
  const charOpacity = interpolate(progress, [0, 0.4, 0.6], [1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Movie frame fading in
  const movieOpacity = interpolate(progress, [0.3, 0.6, 1], [0, 0.8, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Sparkle burst during transition
  const burstProgress = interpolate(frame, [20, 50], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.quad),
  });

  const numSparkles = 12;

  return (
    <AbsoluteFill
      style={{
        background: "linear-gradient(180deg, #0d0221 0%, #1a0533 100%)",
      }}
    >
      {/* Movie frame background (fading in) */}
      {resolvedMovie && (
        <>
          <Img
            src={resolvedMovie}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              filter: "blur(30px) brightness(0.7)",
              transform: `scale(${interpolate(progress, [0, 1], [1.5, 1.2], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
              })})`,
              opacity: movieOpacity * 0.5,
            }}
          />
          <Img
            src={resolvedMovie}
            style={{
              position: "absolute",
              top: "50%",
              left: "50%",
              transform: `translate(-50%, -50%) scale(${interpolate(
                progress,
                [0.3, 1],
                [0.95, 1.05],
                {
                  extrapolateLeft: "clamp",
                  extrapolateRight: "clamp",
                },
              )})`,
              width: "100%",
              objectFit: "contain",
              opacity: movieOpacity,
              boxShadow: "0px 10px 40px rgba(0,0,0,0.5)",
            }}
          />
        </>
      )}

      {/* Character (fading out) */}
      {resolvedChar && (
        <Img
          src={resolvedChar}
          style={{
            position: "absolute",
            top: "10%",
            left: "50%",
            height: "70%",
            transform: `translateX(-50%) scale(${interpolate(progress, [0, 0.5], [1, 1.15], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            })})`,
            objectFit: "contain",
            opacity: charOpacity,
            filter: `blur(${interpolate(progress, [0.3, 0.6], [0, 12], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            })}px)`,
          }}
        />
      )}

      {/* Sparkle burst */}
      {Array.from({ length: numSparkles }).map((_, i) => {
        const angle = (i / numSparkles) * Math.PI * 2;
        const dist = interpolate(burstProgress, [0, 1], [0, 250], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });
        const x = 50 + Math.cos(angle) * (dist / 7.2); // % of 720px
        const y = 50 + Math.sin(angle) * (dist / 12.8); // % of 1280px
        const sparkleSize = interpolate(burstProgress, [0, 0.5, 1], [0, 16, 6], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });
        const sparkleOpacity = interpolate(burstProgress, [0, 0.3, 1], [0, 1, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });

        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: `${x}%`,
              top: `${y}%`,
              width: sparkleSize,
              height: sparkleSize,
              borderRadius: "50%",
              backgroundColor: "#FFD700",
              boxShadow: "0 0 8px #FFD700",
              transform: "translate(-50%, -50%)",
              opacity: sparkleOpacity,
            }}
          />
        );
      })}
    </AbsoluteFill>
  );
};

// ─── Segment 4: Movie World (8–13s = frames 240–390) ───────────────────────

const MovieWorldSegment: React.FC<{
  startTime: number;
  endTime: number;
  movieVideoUrl: string;
  movieFrameUrls: string[];
  energy: string;
}> = ({ startTime, endTime, movieVideoUrl, movieFrameUrls }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const totalFrames = 150; // 5 seconds
  const resolvedVideo = resolveUrl(movieVideoUrl);
  const clipStartFrame = Math.max(0, Math.floor(startTime * fps));
  const clipLengthFrames = Math.max(totalFrames, Math.ceil((endTime - startTime) * fps));
  const clipEndFrame = clipStartFrame + clipLengthFrames;

  const overlayFrame = movieFrameUrls[0] ? resolveUrl(movieFrameUrls[0]) : "";

  return (
    <AbsoluteFill>
      {resolvedVideo && (
        <>
          <OffthreadVideo
            src={resolvedVideo}
            startFrom={clipStartFrame}
            endAt={clipEndFrame}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              filter: "blur(28px) brightness(0.4)",
              transform: `scale(${interpolate(frame, [0, totalFrames], [1.08, 1.18], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
              })})`,
            }}
          />
          <OffthreadVideo
            src={resolvedVideo}
            startFrom={clipStartFrame}
            endAt={clipEndFrame}
            style={{
              position: "absolute",
              inset: 0,
              width: "100%",
              height: "100%",
              objectFit: "contain",
              boxShadow: "0px 10px 40px rgba(0,0,0,0.5)",
            }}
          />
        </>
      )}
      {overlayFrame && (
        <Img
          src={overlayFrame}
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
            objectFit: "cover",
            opacity: interpolate(frame, [0, 20, 45], [0.28, 0.12, 0], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            }),
            filter: "blur(8px)",
          }}
        />
      )}
    </AbsoluteFill>
  );
};

// ─── Segment 5: Brand Close (13–15s = frames 390–450) ──────────────────────

const BrandCloseSegment: React.FC = () => {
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
      {/* Logo */}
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

      {/* Brand name */}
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
        }}
      >
        Once Upon Me
      </div>

      {/* CTA */}
      <div
        style={{
          fontFamily: playfairFamily,
          fontSize: 28,
          fontWeight: 400,
          color: "#888888",
          marginTop: 24,
          opacity: ctaOpacity,
          transform: `translateY(${ctaTranslateY}px)`,
        }}
      >
        Make them the hero
      </div>
    </AbsoluteFill>
  );
};

// ─── Main Composition ──────────────────────────────────────────────────────

export const MovieReelVideo: React.FC<MovieReelVideoProps> = ({
  start_time,
  end_time,
  variant,
  script,
  character_image,
  movie_frame_urls,
  movie_video_url,
  audio_path,
}) => {
  // Timeline segments (all at 30fps)
  const HOOK_START = 0;
  const HOOK_DURATION = 60; // 0–2s
  const CHILD_START = 60;
  const CHILD_DURATION = 90; // 2–5s
  const TRANSFORM_START = 150;
  const TRANSFORM_DURATION = 90; // 5–8s
  const MOVIE_START = 240;
  const MOVIE_DURATION = 150; // 8–13s
  const BRAND_START = 390;
  const BRAND_DURATION = 60; // 13–15s

  // Select movie frames for each segment
  const hookFrame = movie_frame_urls[0] || "";
  const transformFrame = movie_frame_urls[1] || movie_frame_urls[0] || "";
  // Use remaining frames for the movie world segment
  const movieWorldFrames =
    movie_frame_urls.length > 2 ? movie_frame_urls.slice(2) : movie_frame_urls;

  const resolvedAudio = resolveUrl(audio_path);

  return (
    <AbsoluteFill style={{ backgroundColor: "#000000" }}>
      {/* Narration audio track */}
      {resolvedAudio && <Audio src={resolvedAudio} />}

      {/* Segment 1: Hook */}
      <Sequence from={HOOK_START} durationInFrames={HOOK_DURATION}>
        <HookSegment hookLine={script.hookLine} movieFrameUrl={hookFrame} energy={variant.energy} />
      </Sequence>

      {/* Segment 2: Child Character Reveal */}
      <Sequence from={CHILD_START} durationInFrames={CHILD_DURATION}>
        <ChildRevealSegment characterImageUrl={character_image} energy={variant.energy} />
      </Sequence>

      {/* Segment 3: Transformation */}
      <Sequence from={TRANSFORM_START} durationInFrames={TRANSFORM_DURATION}>
        <TransformationSegment
          transformation={variant.transformation}
          characterImageUrl={character_image}
          movieFrameUrl={transformFrame}
          energy={variant.energy}
        />
      </Sequence>

      {/* Segment 4: Movie World */}
      <Sequence from={MOVIE_START} durationInFrames={MOVIE_DURATION}>
        <MovieWorldSegment
          startTime={start_time}
          endTime={end_time}
          movieVideoUrl={movie_video_url}
          movieFrameUrls={movieWorldFrames}
          energy={variant.energy}
        />
      </Sequence>

      {/* Segment 5: Brand Close */}
      <Sequence from={BRAND_START} durationInFrames={BRAND_DURATION}>
        <BrandCloseSegment />
      </Sequence>
    </AbsoluteFill>
  );
};
