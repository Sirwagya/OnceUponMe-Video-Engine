import { interpolate, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Video } from "@remotion/media";

type BrollSceneProps = {
  videoUrl: string;
  startAtSecond: number;
  durationSeconds: number;
};

const resolveVideoSrc = (videoUrl: string): string => {
  if (videoUrl.startsWith("http")) {
    return videoUrl;
  }
  const cleaned = videoUrl.startsWith("staticFile:")
    ? videoUrl.replace("staticFile:", "")
    : videoUrl;
  return staticFile(cleaned);
};

export const BrollScene: React.FC<BrollSceneProps> = ({
  videoUrl,
  startAtSecond,
  durationSeconds,
}) => {
  const { fps } = useVideoConfig();
  const frame = useCurrentFrame();
  const totalFrames = Math.round(durationSeconds * fps);
  const fadeFrames = Math.round(0.5 * fps);

  if (!videoUrl) {
    return null;
  }

  const opacity = interpolate(
    frame,
    [0, fadeFrames, totalFrames - fadeFrames, totalFrames],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
  );

  return (
    <Sequence from={Math.round(startAtSecond * fps)} durationInFrames={totalFrames}>
      <div style={{ position: "absolute", inset: 0, opacity }}>
        <Video
          src={resolveVideoSrc(videoUrl)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
          }}
          muted
        />
      </div>
    </Sequence>
  );
};
