import React from "react";
import { useCurrentFrame, useVideoConfig, interpolate, Easing, AbsoluteFill } from "remotion";

// Sample data for the bar chart
const chartData = [
  { label: "Jan", value: 65, color: "#6366f1" },
  { label: "Feb", value: 85, color: "#8b5cf6" },
  { label: "Mar", value: 45, color: "#a855f7" },
  { label: "Apr", value: 95, color: "#d946ef" },
  { label: "May", value: 75, color: "#ec4899" },
  { label: "Jun", value: 55, color: "#f43f5e" },
];

const BAR_WIDTH = 80;
const BAR_GAP = 40;
const MAX_BAR_HEIGHT = 300;
const STAGGER_DELAY_FRAMES = 8;

export const BarChart: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  // Title fade-in animation (first 0.5 seconds)
  const titleOpacity = interpolate(frame, [0, fps * 0.5], [0, 1], {
    extrapolateRight: "clamp",
    extrapolateLeft: "clamp",
  });

  const titleY = interpolate(frame, [0, fps * 0.5], [-30, 0], {
    extrapolateRight: "clamp",
    extrapolateLeft: "clamp",
    easing: Easing.out(Easing.quad),
  });

  // Calculate the maximum value for scaling
  const maxValue = Math.max(...chartData.map((d) => d.value));

  return (
    <AbsoluteFill
      style={{
        background: "linear-gradient(135deg, #0f0f23 0%, #1a1a3e 50%, #0d0d1f 100%)",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        fontFamily: "Inter, system-ui, sans-serif",
      }}
    >
      {/* Title */}
      <h1
        style={{
          fontSize: 56,
          fontWeight: 700,
          color: "#ffffff",
          marginBottom: 60,
          opacity: titleOpacity,
          transform: `translateY(${titleY}px)`,
          textShadow: "0 4px 20px rgba(99, 102, 241, 0.3)",
        }}
      >
        Monthly Performance
      </h1>

      {/* Chart Container */}
      <div
        style={{
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "center",
          height: MAX_BAR_HEIGHT + 80,
          gap: BAR_GAP,
          padding: "0 40px",
        }}
      >
        {chartData.map((item, index) => {
          // Staggered animation start for each bar
          const barStartFrame = fps * 0.3 + index * STAGGER_DELAY_FRAMES;
          const barEndFrame = barStartFrame + fps * 0.8;

          // Smooth easing animation for bar height
          const progress = interpolate(frame, [barStartFrame, barEndFrame], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: Easing.out(Easing.quad),
          });

          // Calculate the actual bar height
          const barHeight = (item.value / maxValue) * MAX_BAR_HEIGHT * progress;

          // Value label animation (appears after bar grows)
          const valueLabelProgress = interpolate(
            frame,
            [barEndFrame - fps * 0.2, barEndFrame + fps * 0.1],
            [0, 1],
            {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            },
          );

          return (
            <div
              key={item.label}
              style={{
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: 12,
              }}
            >
              {/* Value Label */}
              <span
                style={{
                  fontSize: 24,
                  fontWeight: 600,
                  color: "#ffffff",
                  opacity: valueLabelProgress,
                  transform: `translateY(${interpolate(valueLabelProgress, [0, 1], [10, 0])}px)`,
                }}
              >
                {Math.round(item.value * progress)}
              </span>

              {/* Bar */}
              <div
                style={{
                  width: BAR_WIDTH,
                  height: barHeight,
                  background: `linear-gradient(180deg, ${item.color} 0%, ${item.color}88 100%)`,
                  borderRadius: "8px 8px 0 0",
                  boxShadow: `0 0 30px ${item.color}40, inset 0 2px 10px rgba(255,255,255,0.2)`,
                  position: "relative",
                }}
              >
                {/* Shine effect */}
                <div
                  style={{
                    position: "absolute",
                    top: 0,
                    left: 0,
                    right: 0,
                    height: "50%",
                    background:
                      "linear-gradient(180deg, rgba(255,255,255,0.15) 0%, transparent 100%)",
                    borderRadius: "8px 8px 0 0",
                  }}
                />
              </div>

              {/* Label */}
              <span
                style={{
                  fontSize: 20,
                  fontWeight: 500,
                  color: "#a1a1aa",
                  marginTop: 8,
                  opacity: interpolate(frame, [barStartFrame, barStartFrame + fps * 0.3], [0, 1], {
                    extrapolateLeft: "clamp",
                    extrapolateRight: "clamp",
                  }),
                }}
              >
                {item.label}
              </span>
            </div>
          );
        })}
      </div>

      {/* Subtitle */}
      <p
        style={{
          fontSize: 20,
          color: "#71717a",
          marginTop: 50,
          opacity: interpolate(
            frame,
            [durationInFrames - fps, durationInFrames - fps * 0.5],
            [0, 1],
            { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
          ),
        }}
      >
        Data visualization powered by Remotion
      </p>
    </AbsoluteFill>
  );
};
