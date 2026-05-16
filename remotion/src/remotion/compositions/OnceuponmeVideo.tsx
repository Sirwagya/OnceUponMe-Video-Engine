import { AbsoluteFill } from "remotion";
import { BrollScene } from "./BrollScene";
import { HeygenScene } from "./HeygenScene";
import { MotionGraphicOverlay } from "./MotionGraphicOverlay";

export type OnceuponmeVideoProps = {
  heygenVideoUrl: string;
  brollClips: Array<{
    url: string;
    timestamp: number;
    durationSeconds: number;
  }>;
  motionGraphics: Array<{
    timestamp: number;
    graphicType: string;
    textContent: string;
    durationSeconds: number;
    animationStyle: string;
    colorPalette: string;
  }>;
  totalDurationSeconds: number;
};

export const OnceuponmeVideo: React.FC<OnceuponmeVideoProps> = ({
  heygenVideoUrl,
  brollClips,
  motionGraphics,
  totalDurationSeconds,
}) => {
  return (
    <AbsoluteFill
      style={{
        background: "linear-gradient(180deg, #FFF8F0 0%, #FFF3E2 48%, #FCEEDD 100%)",
        overflow: "hidden",
      }}
    >
      <HeygenScene videoUrl={heygenVideoUrl} durationSeconds={totalDurationSeconds} />

      {brollClips.map((clip, i) => (
        <BrollScene
          key={`${clip.url}-${clip.timestamp}-${i}`}
          videoUrl={clip.url}
          startAtSecond={clip.timestamp}
          durationSeconds={clip.durationSeconds}
        />
      ))}

      {motionGraphics.slice(0, 3).map((mg, i) => (
        <MotionGraphicOverlay
          key={`${mg.graphicType}-${mg.timestamp}-${i}`}
          startAtSecond={mg.timestamp}
          durationSeconds={mg.durationSeconds}
          graphicType={mg.graphicType}
          textContent={mg.textContent}
          animationStyle={mg.animationStyle}
          colorPalette={mg.colorPalette}
        />
      ))}
    </AbsoluteFill>
  );
};
