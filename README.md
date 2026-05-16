# OnceUponMe Video Engine

Automated, production-ready video pipeline for generating personalized cinematic reels.

OnceUponMe operates a **movie-only Movie Reel pipeline**. It ingests a movie clip and a child's name to generate 3-4 cinematic reel variants. All visuals are extracted directly from the movie file — no AI video generation. The pipeline now runs a **Video Understanding + Cleaning layer** first, then performs deterministic segment selection, transition detection, script generation, clip extraction, and Remotion rendering.

## System Requirements

- `ffmpeg` (for clip and frame extraction: `brew install ffmpeg`)
- Python 3.10+
- Node.js + npm (for Remotion rendering)

## Quick Start

```bash
# 1. Setup environment
cp .env.example .env
# Fill in your API keys in .env (GEMINI_API_KEY, ELEVEN_API_KEY)

# 2. Install dependencies (creates virtual environment)
make setup

# 3. Test before spending credits
make dry-run MOVIE=lion_king.mp4 NAME="Aarav"
# or
python3 automate.py --movie lion_king.mp4 --name "Aarav" --dry-run
```

## Project Structure

The codebase is organized into the `oum/` (OnceUponMe) Python package:

```text
oum/
├── core/         # Orchestration and pipeline logic
├── generators/   # AI content generation (scripts, CTA)
├── vision/       # Computer vision, frame analysis, transition detection
├── clients/      # External API clients (ElevenLabs, Remotion, MongoDB)
├── cli/          # CLI command implementations
└── utils/        # Shared helper functions
```

## Architecture & Workflows

OnceUponMe drives a state-machine architecture that uses checkpointing to handle potential API timeouts cleanly.

### System Mindmap

```mermaid
%%{init: {"theme":"base","themeVariables":{"background":"#0f172a","primaryTextColor":"#e5eefc","lineColor":"#8aa1c1","fontFamily":"Inter, Arial, sans-serif"}}}%%
graph LR
    Engine["OnceUponMe Video Engine"]

    subgraph Inputs["Inputs"]
      Movies["Movie files"]
      Name["Child Name"]
    end

    subgraph Core["Core"]
      Checkpoints["Checkpoints"]
      Costing["Cost estimates"]
      Webhooks["Webhook reports"]
      Resilience["Resume + fault tolerance"]
    end

    subgraph Backend["Python backend"]
      FFmpeg["FFmpeg"]
      Remotion["Remotion"]
      Orchestration["AI orchestration"]
      Mongo["MongoDB"]
    end

    subgraph Models["AI services"]
      GPT["Gemini (Scripts)"]
      Eleven["ElevenLabs (TTS)"]
    end

    Movies --> Engine
    Name --> Engine
    Engine --> Checkpoints
    Engine --> Costing
    Engine --> Webhooks
    Engine --> Resilience
    Engine --> FFmpeg
    Engine --> Orchestration
    Engine --> Remotion
    Engine --> Mongo
    Engine --> GPT
    Engine --> Eleven

    classDef center fill:#dbeafe,stroke:#60a5fa,color:#0f172a,stroke-width:2px;
    classDef group fill:#111827,stroke:#334155,color:#e5eefc;
    classDef leaf fill:#f8fafc,stroke:#94a3b8,color:#0f172a;
    class Engine center;
    class Inputs,Core,Backend,Models group;
    class Movies,Name,Checkpoints,Costing,Webhooks,Resilience,FFmpeg,Remotion,Orchestration,Mongo,GPT,Eleven leaf;
```

### Movie Reel Flow (18 Seconds)

```mermaid
%%{init: {"theme":"base","themeVariables":{"background":"#0f172a","primaryTextColor":"#e5eefc","lineColor":"#8aa1c1","fontFamily":"Inter, Arial, sans-serif"}}}%%
graph TD
  Movie["Movie source"] --> Cleaner["movie_cleaner.py<br/>structure understanding"]
  Cleaner --> Segments["Segments from usable windows"]
  Segments --> Frames["Extract 2 frames<br/>per segment"]
    Frames --> Scoring["OpenCV hero scoring"]
  Scoring --> Selected["Select + quality filter + Gemini rerank"]

    Selected --> Script["Timeline-aligned script<br/>(Gemini)"]
    Name["Child Name"] --> Script

    Script --> TTS["ElevenLabs narration"]
    Script --> CTAPrompt["CTA Rules + Props<br/>(GeneratedCta.tsx)"]

    Cleaner --> TransitionDetect["Transition segment from cleaner"]

    TransitionDetect --> IntroClip["FFmpeg: Intro clip"]
    TransitionDetect --> TransClip["FFmpeg: Transition clip"]
    Cleaner --> JumpCuts["Clustered jump-cut windows"]
    JumpCuts --> MovieClip["FFmpeg: Movie clips (4x)"]

    IntroClip --> Render["Remotion Composition<br/>Timeline + CTA + Overlays"]
    TransClip --> Render
    MovieClip --> Render
    TTS --> Render
    CTAPrompt --> Render

    Render --> R1["final_variant.mp4"]

    classDef io fill:#f8fafc,stroke:#94a3b8,color:#0f172a;
    classDef ai fill:#1d4ed8,stroke:#93c5fd,color:#f8fafc;
    classDef cv fill:#b45309,stroke:#fcd34d,color:#f8fafc;
    classDef core fill:#6d28d9,stroke:#c4b5fd,color:#f8fafc;
    classDef out fill:#047857,stroke:#6ee7b7,color:#f8fafc;
    classDef extract fill:#0891b2,stroke:#67e8f9,color:#f8fafc;
    class Movie,Name io;
    class Script,TTS,CTAPrompt ai;
    class Segments,Frames,Scoring,Selected,Cleaner,JumpCuts cv;
    class Render core;
    class TransitionDetect,IntroClip,TransClip,MovieClip extract;
    class R1 out;
```

## Running the Pipeline

Generates 3-4 distinct cinematic social reels using a movie file and the child's name. All visuals are extracted from the movie — no AI video generation.

```bash
# Using Make
make run MOVIE=movie.mp4 NAME="Aarav" VARIANTS=3

# Or directly with Python
python automate.py --movie movie.mp4 --name "Aarav" --variants 3
```

## Resilience & Recovery

The pipeline is fault-tolerant using a robust Checkpoint & Resume system. If a run crashes or an API times out:

```bash
make resume MOVIE=movie.mp4 NAME="Aarav"
# or
python automate.py --movie movie.mp4 --name "Aarav" --resume
```

Using `--resume` will detect the latest checkpointed run, validate previously generated outputs, and skip regenerating completed variants or API calls when possible.

## Output Structure

Each run creates a timestamped sandbox folder:

```text
output/
├── run_20260404_143022/      ← timestamped run folder
    ├── .pipeline_checkpoint.json
    ├── manifest.json         ← Full data manifest (paths, scripts, timestamps)
    ├── segment_frames/       ← extracted frames for OpenCV scoring
  ├── analysis/
  │   ├── movie_analysis.json
  │   └── clean_movie_data.json   ← cleaner output (credits, transition, usable windows)
    ├── extracted_clips/      ← ffmpeg-extracted clips (intro, transition, movie)
    ├── variants.json
    ├── v1/                   ← Variant 1 sandbox
    │   ├── transition_timestamps.json
    │   ├── script.json       ← carries 4 timeline segments
    │   ├── cta_prompt.txt    ← CTA text/prompt record
    │   ├── audioIntro.mp3    ← TTS for intro segment
    │   ├── audioTransition.mp3  ← TTS for transition segment
    │   ├── audioMovie.mp3    ← TTS for movie segment
    │   ├── audioCta.mp3      ← TTS for CTA segment
    │   ├── GeneratedCta.tsx
    │   └── final_variant.mp4
    ├── v2/
    └── pipeline.log
```

Each final variant is rendered as a **dynamically-timed** vertical `720x1280` Remotion composition. The exact length of each segment is dictated by the duration of its TTS audio:

- **Intro**: Duration of `audioIntro.mp3` (fallback: 5s)
- **Transition**: Duration of `audioTransition.mp3` (fallback: 4s)
- **Movie jump cuts**: Duration of `audioMovie.mp3` (fallback: 11s)
- **CTA**: Duration of `audioCta.mp3` + 0.5s buffer (fallback: 3.5s)

## Video Understanding + Cleaning

Before any segment scoring, the pipeline runs `movie_cleaner.py` to understand movie structure.

Cleaner output includes:

- `credit_segments` (intro/end/text-heavy dark runs)
- `boring_credits` / `transition_credits`
- `content_start` / `content_end`
- `transition_segment` (start detected, fixed 4.0s duration)
- `usable_segments` (credits removed, transition retained)
- `jump_cut_windows` (deterministic, cluster-consistent movie windows)

## Transition Detection

Transition detection is cleaner-first. The pipeline consumes cleaner transition timestamps directly.
When cleaner transition is unavailable, `transition_detector.py` falls back to an intro-skip-aware fixed-duration anchor.

| Strategy     | Method                                                                               | When                     |
| ------------ | ------------------------------------------------------------------------------------ | ------------------------ |
| **Primary**  | Black background + uniform dark + face present for >= 0.5s, then fixed 4.0s duration | Default path             |
| **Fallback** | Fixed-duration anchor after intro skip (`start = INTRO_SKIP + 40% of remaining`)     | Cleaner data unavailable |

The detected boundaries split each segment into:

- **Intro portion** — real child, establishes presence
- **Transition portion** — identity transformation moment
- **Movie continuation** — stylized cinematic experience

## Content Rules & Validation

- **Timeline Sync**: Narration is broken into 4 segments (`intro`, `transition`, `movie`, `cta`) and each segment's TTS audio dynamically determines its visual clip duration. Clips are extracted to exactly match the voiceover length, and subtitles are chunked into static 4-word segments to prevent UI clutter.
- **Script Enforcement**: Generated scripts are retried unless they satisfy segment word limits, transformation-cue checks, banned-phrase filtering, and timing windows for each stage.
- **Identity Transformation**: Transition phrases must describe the child becoming a cinematic version of themselves — no "world transport" language allowed.
- **CTA Rules Contract**: The final CTA component is rendered by GeneratedCta.tsx. It stays deterministic, uses frame-driven interpolation only, and remains limited to two text elements.
- **Segment Selection**: Deterministic scoring plus hard rejection for no-face, low-motion, and low-brightness segments. Final candidates are optionally reranked with Gemini.
- **Data Persistence**: All metadata (scripts, validation state, timing profiles, transition timestamps, and local file references) are preserved in MongoDB for production auditability.

## Quality Control Guarantees

- **Visual Narration Only**: Scripts are rejected if they drift into generic storytelling or banned phrases like `hero`, `battle`, `saved`, `victory`, `entered a world`, or `transported`.
- **Deterministic CTA Branding**: CTA layout is fixed, minimal, and rules-locked so the final 4 seconds render consistently across runs.
- **Overlay Discipline**: Remotion maps each overlay to its exact segment window with fade-only timing so no text spills across scene boundaries.
- **Manifest Traceability**: Each successful variant stores `script`, `cta_prompt`, `validated`, `timing_profile`, and `transition_timestamps` in `manifest.json`.

## ElevenLabs TTS Configuration

The pipeline uses ElevenLabs for generating voiceover narration. Set these environment variables in your `.env` file:

```bash
# Required — your ElevenLabs API key
ELEVEN_API_KEY=your_api_key_here

# Voice ID (NOT the voice name). Find IDs at https://elevenlabs.io/app/voice-library
# Examples:
#   Rachel (default): 21m00Tcm4TlvDq8ikWAM
#   Domi:             AZnzlk1XvdvUeBnXmlld
#   Bella:            EXAVITQu4vr4xnSDxMaL
#   Antoni:           ErXwobaYiN019PkySvjV
#   Josh:             TxGEqnHWrfWFTfGW9XjX
#   Sam:              yoZ06aMxZJJ28mfd3POQ
ELEVEN_VOICE=21m00Tcm4TlvDq8ikWAM

# Model ID (optional, defaults to eleven_multilingual_v2)
# Options: eleven_multilingual_v2, eleven_monolingual_v1, eleven_turbo_v2_5
ELEVEN_MODEL=eleven_multilingual_v2
```

### Finding Your Voice ID

1. Go to the [ElevenLabs Voice Library](https://elevenlabs.io/app/voice-library)
2. Click on your desired voice
3. Copy the **Voice ID** from the voice settings panel
4. Set it in `.env` as `ELEVEN_VOICE=<your_voice_id>`

> **Important:** Do not use the voice _name_ (e.g., "Rachel"). The API requires the alphanumeric Voice ID.

## Troubleshooting

### Pipeline fails with "Another pipeline run is already active"

Delete the lock file: `rm .pipeline.lock`

### ElevenLabs returns `voice_not_found`

You are using a voice name instead of a Voice ID. See the [ElevenLabs TTS Configuration](#elevenlabs-tts-configuration) section above.

### Checking Previous Runs

Check the `manifest.json` in each run folder or query the MongoDB collection for the full record of generated scripts and paths.
