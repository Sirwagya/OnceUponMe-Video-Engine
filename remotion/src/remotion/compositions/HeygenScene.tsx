import { staticFile, useVideoConfig } from "remotion";
import { Video } from "@remotion/media";

type HeygenSceneProps = {
  videoUrl: string;
  durationSeconds: number;
};

const resolveVideoSrc = (videoUrl: string): string => {
  if (!videoUrl) {
    return "";
  }
  if (videoUrl.startsWith("http")) {
    return videoUrl;
  }
  const cleaned = videoUrl.startsWith("staticFile:")
    ? videoUrl.replace("staticFile:", "")
    : videoUrl;
  return staticFile(cleaned);
};

export const HeygenScene: React.FC<HeygenSceneProps> = ({ videoUrl, durationSeconds }) => {
  const { fps } = useVideoConfig();

  if (!videoUrl) {
    return null;
  }

  return (
    <Video
      src={resolveVideoSrc(videoUrl)}
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        width: "100%",
        height: "100%",
        objectFit: "cover",
      }}
      trimAfter={Math.round(durationSeconds * fps)}
    />
  );
};
