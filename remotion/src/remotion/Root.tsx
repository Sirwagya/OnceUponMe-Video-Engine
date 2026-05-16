import { Composition } from "remotion";
import type { CalculateMetadataFunction } from "remotion";
import { Main } from "./MyComp/Main";
import {
  COMP_NAME,
  defaultMyCompProps,
  DURATION_IN_FRAMES,
  VIDEO_FPS,
  VIDEO_HEIGHT,
  VIDEO_WIDTH,
} from "../types/constants";
import { NextLogo } from "./MyComp/NextLogo";
import { BarChart } from "./BarChart";
import { Intro } from "./Intro";
import { ManFalling } from "./ManFalling";
import { OnceUponMe } from "./OnceUponMe";
import { OnceUponMe2 } from "./OnceUponMe2";
import { OnceUponMe3 } from "./OnceUponMe3";
import { OnceuponmeVideo } from "./compositions/OnceuponmeVideo";
import type { OnceuponmeVideoProps } from "./compositions/OnceuponmeVideo";
import { MovieReelVideo } from "./compositions/MovieReelVideo";
import type { MovieReelVideoProps } from "./compositions/MovieReelVideo";
import {
  MovieReel,
  durationInFrames as movieReelDurationInFrames,
  fps as movieReelFps,
  height as movieReelHeight,
  width as movieReelWidth,
} from "./compositions/MovieReel";
import type { MovieReelProps } from "./compositions/MovieReel";

const calculateOnceuponmeMetadata: CalculateMetadataFunction<OnceuponmeVideoProps> = async ({
  props,
}) => {
  return {
    durationInFrames: Math.ceil(props.totalDurationSeconds * 30),
    fps: 30,
    width: 720,
    height: 1280,
  };
};

const calculateMovieReelMetadata: CalculateMetadataFunction<MovieReelVideoProps> = async ({
  props,
}) => {
  return {
    durationInFrames: Math.ceil(props.total_duration_seconds * 30),
    fps: 30,
    width: 720,
    height: 1280,
  };
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id={COMP_NAME}
        component={Main}
        durationInFrames={DURATION_IN_FRAMES}
        fps={VIDEO_FPS}
        width={VIDEO_WIDTH}
        height={VIDEO_HEIGHT}
        defaultProps={defaultMyCompProps}
      />
      <Composition
        id="NextLogo"
        component={NextLogo}
        durationInFrames={300}
        fps={30}
        width={140}
        height={140}
        defaultProps={{
          outProgress: 0,
        }}
      />
      {/* Animated Bar Chart - 5 seconds at 30fps */}
      <Composition
        id="BarChart"
        component={BarChart}
        durationInFrames={150}
        fps={30}
        width={1280}
        height={720}
      />
      {/* Personal Intro - Name, Bio & Tech Stack */}
      <Composition
        id="Intro"
        component={Intro}
        durationInFrames={570}
        fps={60}
        width={1920}
        height={1080}
      />
      {/* Man Falling Animation */}
      <Composition
        id="ManFalling"
        component={ManFalling}
        durationInFrames={300}
        fps={60}
        width={1024}
        height={1024}
      />
      {/* Once Upon Me - Logo Motion Graphic (9:16 vertical) */}
      <Composition
        id="OnceUponMe"
        component={OnceUponMe}
        durationInFrames={165}
        fps={30}
        width={1080}
        height={1920}
      />
      {/* Once Upon Me v2 - "create their story today" + Logo Reveal (9:16 vertical) */}
      <Composition
        id="OnceUponMe2"
        component={OnceUponMe2}
        durationInFrames={165}
        fps={30}
        width={1080}
        height={1920}
      />
      {/* Once Upon Me v3 - "Only 12 movies" + "Create theirs" + Logo Reveal (9:16 vertical) */}
      <Composition
        id="OnceUponMe3"
        component={OnceUponMe3}
        durationInFrames={240}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="OnceuponmeVideo"
        component={OnceuponmeVideo}
        durationInFrames={900}
        fps={30}
        width={720}
        height={1280}
        defaultProps={
          {
            heygenVideoUrl: "",
            brollClips: [],
            motionGraphics: [],
            totalDurationSeconds: 30,
          } satisfies OnceuponmeVideoProps
        }
        calculateMetadata={calculateOnceuponmeMetadata}
      />
      <Composition
        id="MovieReelVideo"
        component={MovieReelVideo}
        durationInFrames={450}
        fps={30}
        width={720}
        height={1280}
        defaultProps={
          {
            start_time: 0,
            end_time: 8,
            variant: {
              id: "v1",
              hook: "exciting",
              energy: "medium",
              pace: "medium",
              transformation: "magic dissolve",
            },
            script: {
              narration: "",
              hookLine: "",
            },
            character_image: "",
            movie_frame_urls: [],
            movie_video_url: "",
            audio_path: "",
            total_duration_seconds: 15,
          } satisfies MovieReelVideoProps
        }
        calculateMetadata={calculateMovieReelMetadata}
      />
      <Composition
        id="MovieReel"
        component={MovieReel}
        durationInFrames={movieReelDurationInFrames}
        fps={movieReelFps}
        width={movieReelWidth}
        height={movieReelHeight}
        defaultProps={
          {
            introClip: "",
            transitionClip: "",
            movieClips: [],
            audioIntro: "",
            audioTransition: "",
            audioMovie: "",
            audioCta: "",
            introDurationFrames: 150,
            transitionDurationFrames: 120,
            movieDurationFrames: 330,
            ctaDurationFrames: 105,
            script: {
              intro_segment: "",
              transition_segment: "",
              movie_segment: "",
              cta_segment: "",
              full_narration: "",
              transition_phrase: "",
            },
            ctaComponent: "",
            childName: "",
          } as MovieReelProps
        }
        calculateMetadata={async ({ props }) => {
          const totalFrames =
            (props.introDurationFrames ?? 150) +
            (props.transitionDurationFrames ?? 120) +
            (props.movieDurationFrames ?? 330) +
            (props.ctaDurationFrames ?? 105);
          return {
            durationInFrames: totalFrames,
            fps: movieReelFps,
            width: movieReelWidth,
            height: movieReelHeight,
          };
        }}
      />
    </>
  );
};
