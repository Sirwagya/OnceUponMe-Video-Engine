import { Easing, interpolate, Sequence, spring, useCurrentFrame, useVideoConfig } from "remotion";

const PALETTES: Record<string, { primary: string; secondary: string; text: string }> = {
  warm_amber: { primary: "#F5C842", secondary: "#FFF3C4", text: "#412402" },
  soft_rose: { primary: "#F4C0D1", secondary: "#FBEAF0", text: "#4B1528" },
  sky_pastel: { primary: "#B5D4F4", secondary: "#E6F1FB", text: "#042C53" },
  cream_gold: { primary: "#FAC775", secondary: "#FAEEDA", text: "#412402" },
};

type MotionGraphicOverlayProps = {
  startAtSecond: number;
  durationSeconds: number;
  graphicType: string;
  textContent: string;
  animationStyle: string;
  colorPalette: string;
};

type GraphicContentProps = {
  graphicType: string;
  textContent: string;
  animationStyle: string;
  colorPalette: string;
  durationSeconds: number;
};

export const MotionGraphicOverlay: React.FC<MotionGraphicOverlayProps> = ({
  startAtSecond,
  durationSeconds,
  graphicType,
  textContent,
  animationStyle,
  colorPalette,
}) => {
  const { fps } = useVideoConfig();

  return (
    <Sequence
      from={Math.round(startAtSecond * fps)}
      durationInFrames={Math.round(durationSeconds * fps)}
    >
      <GraphicContent
        graphicType={graphicType}
        textContent={textContent}
        animationStyle={animationStyle}
        colorPalette={colorPalette}
        durationSeconds={durationSeconds}
      />
    </Sequence>
  );
};

const GraphicContent: React.FC<GraphicContentProps> = ({
  graphicType,
  textContent,
  animationStyle,
  colorPalette,
  durationSeconds,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const palette = PALETTES[colorPalette] ?? PALETTES.warm_amber;

  const entrance = (() => {
    if (animationStyle === "spring_pop") {
      return spring({ frame, fps, config: { damping: 200 } });
    }
    if (animationStyle === "bouncy_entrance") {
      return spring({ frame, fps, config: { damping: 8 } });
    }
    if (animationStyle === "slide_up") {
      return interpolate(frame, [0, Math.round(0.4 * fps)], [0, 1], {
        easing: Easing.out(Easing.quad),
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
    }
    if (animationStyle === "page_turn") {
      return spring({ frame, fps, config: { damping: 20, stiffness: 200 } });
    }
    return interpolate(frame, [0, Math.round(0.3 * fps)], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
  })();

  const totalFrames = Math.round(durationSeconds * fps);
  const exitStart = totalFrames - Math.round(0.3 * fps);
  const exitFade = interpolate(frame, [exitStart, totalFrames], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const opacity = Math.min(entrance, exitFade);
  const scale =
    animationStyle === "spring_pop" || animationStyle === "bouncy_entrance"
      ? interpolate(entrance, [0, 1], [0.6, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : 1;
  const translateY =
    animationStyle === "slide_up"
      ? interpolate(entrance, [0, 1], [40, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      : 0;

  if (graphicType === "title_card") {
    return (
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          backgroundColor: `${palette.secondary}CC`,
          opacity,
        }}
      >
        <div
          style={{
            transform: `scale(${scale}) translateY(${translateY}px)`,
            backgroundColor: palette.primary,
            borderRadius: 24,
            padding: "32px 56px",
            boxShadow: "none",
          }}
        >
          <p
            style={{
              fontSize: 72,
              fontWeight: 700,
              color: palette.text,
              margin: 0,
              fontFamily: '"Trebuchet MS", Georgia, serif',
              textAlign: "center",
              lineHeight: 1.2,
            }}
          >
            {textContent}
          </p>
        </div>
      </div>
    );
  }

  if (graphicType === "lower_third") {
    return (
      <div
        style={{
          position: "absolute",
          bottom: 80,
          left: 60,
          right: 60,
          opacity,
          transform: `translateY(${translateY}px)`,
        }}
      >
        <div
          style={{
            backgroundColor: `${palette.primary}E6`,
            borderRadius: 16,
            padding: "16px 32px",
          }}
        >
          <p
            style={{
              fontSize: 42,
              fontWeight: 600,
              color: palette.text,
              margin: 0,
              fontFamily: '"Trebuchet MS", Georgia, serif',
            }}
          >
            {textContent}
          </p>
        </div>
      </div>
    );
  }

  if (graphicType === "countdown") {
    const remaining = Math.max(1, Math.ceil(durationSeconds - frame / fps));
    return (
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          opacity,
        }}
      >
        <div
          style={{
            width: 220,
            height: 220,
            borderRadius: "50%",
            backgroundColor: `${palette.secondary}DD`,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transform: `scale(${scale})`,
          }}
        >
          <p
            style={{
              fontSize: 92,
              fontWeight: 700,
              color: palette.text,
              margin: 0,
              fontFamily: '"Trebuchet MS", Georgia, serif',
            }}
          >
            {textContent || String(remaining)}
          </p>
        </div>
      </div>
    );
  }

  if (graphicType === "sparkle_burst") {
    const numSparkles = 8;
    const burstProgress = interpolate(frame, [0, Math.round(0.5 * fps)], [0, 1], {
      easing: Easing.out(Easing.quad),
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });

    return (
      <div style={{ position: "absolute", inset: 0, opacity }}>
        {Array.from({ length: numSparkles }).map((_, i) => {
          const angle = (i / numSparkles) * Math.PI * 2;
          const distance = interpolate(burstProgress, [0, 1], [0, 180], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
          const x = 50 + Math.cos(angle) * distance;
          const y = 50 + Math.sin(angle) * distance;
          const size = interpolate(burstProgress, [0, 0.5, 1], [0, 24, 12], {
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
                width: size,
                height: size,
                borderRadius: "50%",
                backgroundColor: palette.primary,
                transform: "translate(-50%, -50%)",
              }}
            />
          );
        })}
        {textContent ? (
          <div
            style={{
              position: "absolute",
              inset: 0,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <p
              style={{
                fontSize: 56,
                fontWeight: 700,
                color: palette.text,
                fontFamily: '"Trebuchet MS", Georgia, serif',
                transform: `scale(${scale})`,
                margin: 0,
              }}
            >
              {textContent}
            </p>
          </div>
        ) : null}
      </div>
    );
  }

  if (graphicType === "transition" || graphicType === "story_page_turn") {
    const turnProgress = interpolate(frame, [0, totalFrames], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    const panelTranslate = interpolate(turnProgress, [0, 1], [100, -6], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    const panelRotation = interpolate(turnProgress, [0, 1], [18, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    return (
      <div style={{ position: "absolute", inset: 0, overflow: "hidden", opacity }}>
        <div
          style={{
            position: "absolute",
            top: 0,
            bottom: 0,
            right: `${panelTranslate}%`,
            width: "110%",
            background: `linear-gradient(90deg, ${palette.secondary}, ${palette.primary})`,
            transform: `rotateY(${panelRotation}deg)`,
            transformOrigin: "right center",
            borderTopLeftRadius: 32,
            borderBottomLeftRadius: 32,
            boxShadow: "0 0 24px rgba(0,0,0,0.08)",
          }}
        />
        {textContent ? (
          <div
            style={{
              position: "absolute",
              inset: 0,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <p
              style={{
                color: palette.text,
                fontFamily: '"Trebuchet MS", Georgia, serif',
                fontSize: 54,
                fontWeight: 700,
                margin: 0,
                opacity,
              }}
            >
              {textContent}
            </p>
          </div>
        ) : null}
      </div>
    );
  }

  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        opacity,
      }}
    >
      <div
        style={{
          backgroundColor: `${palette.secondary}CC`,
          borderRadius: 20,
          padding: "24px 48px",
          transform: `scale(${scale}) translateY(${translateY}px)`,
        }}
      >
        <p
          style={{
            fontSize: 56,
            fontWeight: 600,
            color: palette.text,
            margin: 0,
            fontFamily: '"Trebuchet MS", Georgia, serif',
            textAlign: "center",
          }}
        >
          {textContent}
        </p>
      </div>
    </div>
  );
};
