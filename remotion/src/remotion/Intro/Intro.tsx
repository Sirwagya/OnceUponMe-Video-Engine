import React from "react";
import {
  useCurrentFrame,
  useVideoConfig,
  interpolate,
  Easing,
  AbsoluteFill,
  Img,
  spring,
  interpolateColors,
} from "remotion";
import { loadFont, fontFamily } from "@remotion/google-fonts/Inter";

loadFont("normal", {
  subsets: ["latin"],
  weights: ["300", "400", "500", "600", "700"],
});

// Tech stack data with Devicon CDN URLs (deliberately mixed/random)
const techStack = [
  {
    name: "Next.js",
    icon: "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/nextjs/nextjs-original.svg",
    color: "#ffffff",
  },
  {
    name: "TypeScript",
    icon: "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/typescript/typescript-original.svg",
    color: "#3178C6",
  },
  {
    name: "Node.js",
    icon: "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/nodejs/nodejs-original.svg",
    color: "#83CD29",
  },
  {
    name: "Tailwind",
    icon: "https://cdn.jsdelivr.net/npm/simple-icons@v11/icons/tailwindcss.svg",
    color: "#38BDF8",
  },
  {
    name: "PostgreSQL",
    icon: "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/postgresql/postgresql-original.svg",
    color: "#336791",
  },
  {
    name: "Docker",
    icon: "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/docker/docker-original.svg",
    color: "#2496ED",
  },
  {
    name: "AWS",
    icon: "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/amazonwebservices/amazonwebservices-original-wordmark.svg",
    color: "#FF9900",
  },
  {
    name: "Python",
    icon: "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/python/python-original.svg",
    color: "#3776AB",
  },
  {
    name: "Figma",
    icon: "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/figma/figma-original.svg",
    color: "#F24E1E",
  },
  {
    name: "Git",
    icon: "https://cdn.jsdelivr.net/gh/devicons/devicon/icons/git/git-original.svg",
    color: "#F05032",
  },
];

// Timing constants (in frames at 60fps)
const NAME_HOLD = 150; // Name visible for 2.5s
const MORPH_1_START = NAME_HOLD;
const MORPH_1_DURATION = 60; // 1s morph
const BIO_START = MORPH_1_START + MORPH_1_DURATION;
const BIO_HOLD = 120; // Bio visible for 2s
const MORPH_2_START = BIO_START + BIO_HOLD;
const MORPH_2_DURATION = 60; // 1s morph
const TECH_START = MORPH_2_START + MORPH_2_DURATION;

// Main Intro composition with custom morph transitions
export const Intro: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // === PHASE CALCULATIONS ===

  // Phase 1: Name (0 - 75)
  const isNamePhase = frame < MORPH_1_START;

  // Morph 1: Name → Bio (75 - 105)
  const isMorph1 = frame >= MORPH_1_START && frame < BIO_START;
  const morph1Progress = interpolate(frame, [MORPH_1_START, BIO_START], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.cubic),
  });

  // Phase 2: Bio (105 - 165)
  const isBioPhase = frame >= BIO_START && frame < MORPH_2_START;

  // Morph 2: Bio → Tech (165 - 195)
  const isMorph2 = frame >= MORPH_2_START && frame < TECH_START;
  const morph2Progress = interpolate(frame, [MORPH_2_START, TECH_START], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.cubic),
  });

  // Phase 3: Tech Stack (195+)
  const isTechPhase = frame >= TECH_START;

  // === BACKGROUND COLOR MORPHING ===
  const bgColor = (() => {
    if (isNamePhase) return "#0a0a0a";
    if (isMorph1) {
      return interpolateColors(morph1Progress, [0, 1], ["#0a0a0a", "#fafafa"]);
    }
    if (isBioPhase) return "#fafafa";
    if (isMorph2) {
      return interpolateColors(morph2Progress, [0, 1], ["#fafafa", "#0f0f1a"]);
    }
    return "#0f0f1a";
  })();

  const glowX = 50 + Math.sin(frame * 0.02) * 12;
  const glowY = 40 + Math.cos(frame * 0.018) * 10;
  const glowX2 = 70 + Math.cos(frame * 0.012) * 14;
  const glowY2 = 60 + Math.sin(frame * 0.016) * 12;

  const bgGradient = (() => {
    if (isNamePhase || (isMorph1 && morph1Progress < 0.5)) {
      return `radial-gradient(1200px 800px at ${glowX}% ${glowY}%, #202025 0%, #0b0b0f 60%, ${bgColor} 100%)`;
    }
    if (isMorph1 || isBioPhase || (isMorph2 && morph2Progress < 0.5)) {
      return `radial-gradient(900px 700px at ${glowX}% ${glowY}%, #ffffff 0%, #f6f6f8 45%, ${bgColor} 100%)`;
    }
    return `radial-gradient(900px 700px at ${glowX2}% ${glowY2}%, #1d1d2f 0%, #0f0f1a 45%, #0b0b12 100%)`;
  })();

  // === NAME TEXT ===
  const name = "I am Sirwagya Shekhar";
  const nameOpacity = (() => {
    if (isNamePhase) return 1;
    if (isMorph1) return 1 - morph1Progress;
    return 0;
  })();
  const nameScale = (() => {
    if (isNamePhase) return 1;
    if (isMorph1) return 1 + morph1Progress * 0.1; // Slight scale up during morph
    return 1;
  })();
  const nameY = isMorph1 ? morph1Progress * -50 : 0;

  // === BIO TEXT ===
  const bio = "Software Developer Intern";
  const bioOpacity = (() => {
    if (isMorph1) return morph1Progress;
    if (isBioPhase) return 1;
    if (isMorph2) return 1 - morph2Progress;
    return 0;
  })();
  const bioScale = (() => {
    if (isMorph1) return 0.9 + morph1Progress * 0.1;
    if (isBioPhase) return 1;
    if (isMorph2) return 1 - morph2Progress * 0.1;
    return 1;
  })();
  const bioY = (() => {
    if (isMorph1) return 50 * (1 - morph1Progress);
    if (isMorph2) return morph2Progress * -50;
    return 0;
  })();

  // === TECH STACK ===
  const techOpacity = (() => {
    if (isMorph2) return morph2Progress;
    if (isTechPhase) return 1;
    return 0;
  })();
  const techFrameOffset = frame - TECH_START;

  return (
    <AbsoluteFill
      style={{
        background: bgGradient,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        fontFamily,
      }}
    >
      {/* Ambient light layers for Apple-like feel */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(600px 600px at 15% 20%, rgba(120,120,255,0.16) 0%, rgba(120,120,255,0) 60%), radial-gradient(500px 500px at 85% 80%, rgba(255,120,180,0.18) 0%, rgba(255,120,180,0) 60%)",
          filter: "blur(10px)",
          opacity: isBioPhase || isMorph2 || isTechPhase ? 0.7 : 0.35,
          transform: `translateY(${Math.sin(frame * 0.01) * 8}px)`,
        }}
      />
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(900px 900px at 50% 50%, rgba(255,255,255,0.06) 0%, rgba(255,255,255,0) 60%)",
          mixBlendMode: "screen",
          opacity: 0.6,
        }}
      />
      {/* NAME TEXT */}
      {(isNamePhase || isMorph1) && (
        <h1
          style={{
            position: "absolute",
            margin: 0,
            fontSize: 92,
            fontWeight: 600,
            color: "#ffffff",
            letterSpacing: "-0.03em",
            display: "flex",
            opacity: nameOpacity,
            transform: `scale(${nameScale}) translateY(${nameY}px)`,
          }}
        >
          {name.split("").map((char, index) => {
            const delay = index * 2;
            const charOpacity = interpolate(frame, [delay, delay + fps * 0.3], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            });
            const charY = interpolate(frame, [delay, delay + fps * 0.3], [20, 0], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
              easing: Easing.out(Easing.quad),
            });
            return (
              <span
                key={index}
                style={{
                  opacity: isNamePhase ? charOpacity : 1,
                  transform: isNamePhase ? `translateY(${charY}px)` : "none",
                  display: "inline-block",
                  whiteSpace: "pre",
                }}
              >
                {char}
              </span>
            );
          })}
        </h1>
      )}

      {/* BIO TEXT */}
      {(isMorph1 || isBioPhase || isMorph2) && (
        <div
          style={{
            position: "absolute",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 18,
            opacity: bioOpacity,
            transform: `scale(${bioScale}) translateY(${bioY}px)`,
          }}
        >
          <h2
            style={{
              margin: 0,
              fontSize: 80,
              fontWeight: 600,
              color: "#0a0a0a",
              letterSpacing: "-0.02em",
            }}
          >
            {bio}
          </h2>
          <div
            style={{
              fontSize: 22,
              color: "#5a5a5a",
              letterSpacing: "0.08em",
              textTransform: "uppercase",
            }}
          >
            Sirwagya Shekhar
          </div>
        </div>
      )}

      {/* TECH STACK */}
      {(isMorph2 || isTechPhase) && (
        <div
          style={{
            position: "absolute",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 50,
            opacity: techOpacity,
            transform: `translateY(${isMorph2 ? 50 * (1 - morph2Progress) : 0}px)`,
          }}
        >
          {/* Title */}
          <h3
            style={{
              fontSize: 40,
              fontWeight: 500,
              color: "#c6c6d6",
              letterSpacing: "0.16em",
              textTransform: "uppercase",
            }}
          >
            Tech Stack
          </h3>

          {/* Icons Grid */}
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              justifyContent: "center",
              gap: 40,
              maxWidth: 900,
            }}
          >
            {techStack.map((tech, index) => {
              const staggerDelay = fps * 0.3 + index * 4;

              const scale = isTechPhase
                ? spring({
                    frame: techFrameOffset,
                    fps,
                    delay: staggerDelay,
                    config: { damping: 12, stiffness: 100 },
                  })
                : 0;

              const iconOpacity = isTechPhase
                ? interpolate(techFrameOffset, [staggerDelay, staggerDelay + fps * 0.3], [0, 1], {
                    extrapolateLeft: "clamp",
                    extrapolateRight: "clamp",
                  })
                : 0;

              // Subtle floating animation
              const floatOffset = Math.sin((frame + index * 10) * 0.05) * 3;

              return (
                <div
                  key={tech.name}
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    gap: 12,
                    opacity: iconOpacity,
                    transform: `scale(${scale}) translateY(${floatOffset}px)`,
                  }}
                >
                  <div
                    style={{
                      width: 74,
                      height: 74,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      background:
                        "linear-gradient(180deg, rgba(255,255,255,0.08) 0%, rgba(255,255,255,0.02) 100%)",
                      borderRadius: 18,
                      border: "1px solid rgba(255,255,255,0.08)",
                      boxShadow: `0 18px 50px ${tech.color}22`,
                      backdropFilter: "blur(10px)",
                    }}
                  >
                    <Img src={tech.icon} style={{ width: 44, height: 44 }} />
                  </div>
                  <span
                    style={{
                      fontSize: 14,
                      fontWeight: 500,
                      color: "#808090",
                    }}
                  >
                    {tech.name}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
