"""
Remotion rendering helpers for the OnceUponMe movie reel pipeline.
"""

from __future__ import annotations

import functools
import http.server
import json
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
REMOTION_DIR = PROJECT_ROOT / "remotion"


def _prepare_media_file(source: str | Path, temp_dir: Path, target_name: str) -> str:
    source_path = Path(source).expanduser().resolve()
    if not source_path.exists():
        raise FileNotFoundError(f"Media asset not found: {source_path}")
    staged_path = temp_dir / target_name
    shutil.copy2(source_path, staged_path)
    return target_name


def _start_media_server(directory: Path) -> tuple[http.server.ThreadingHTTPServer, threading.Thread, str]:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, thread, f"http://{host}:{port}"


def _build_render_props(props: dict[str, Any], temp_dir: Path, base_url: str) -> dict[str, Any]:
    render_props = dict(props)
    
    # Handle single media files (video clips + audio segments)
    single_media = {
        "introClip": "intro_clip.mp4",
        "transitionClip": "transition_clip.mp4",
        "audioIntro": "audioIntro.mp3",
        "audioTransition": "audioTransition.mp3",
        "audioMovie": "audioMovie.mp3",
        "audioCta": "audioCta.mp3",
    }
    for prop_name, target_name in single_media.items():
        prop_value = render_props.get(prop_name)
        if not prop_value or not str(prop_value).strip():
            continue
        filename = _prepare_media_file(prop_value, temp_dir, target_name)
        render_props[prop_name] = f"{base_url}/{filename}"

    # Handle movieClips array
    movie_clips = render_props.get("movieClips")
    if movie_clips and isinstance(movie_clips, list):
        staged_clips = []
        for idx, clip_path in enumerate(movie_clips):
            if not clip_path or not str(clip_path).strip():
                continue
            target_name = f"movie_clip_{idx}.mp4"
            filename = _prepare_media_file(clip_path, temp_dir, target_name)
            staged_clips.append(f"{base_url}/{filename}")
        render_props["movieClips"] = staged_clips

    return render_props


def render_remotion_video(
    composition: str,
    props: dict[str, Any],
    output_path: str | Path,
    timeout_seconds: int = 1200,
) -> Path:
    """
    Render a Remotion composition to a local MP4 file.
    """
    if not REMOTION_DIR.exists():
        raise FileNotFoundError(f"Remotion project directory not found: {REMOTION_DIR}")

    output_file = Path(output_path).expanduser().resolve()
    output_file.parent.mkdir(parents=True, exist_ok=True)

    temp_dir = Path(tempfile.mkdtemp(prefix="remotion-media-"))
    server = None
    thread = None

    try:
        server, thread, base_url = _start_media_server(temp_dir)
        render_props = _build_render_props(props, temp_dir, base_url)
        props_json = json.dumps(render_props, separators=(",", ":"))

        cmd = [
            "npx",
            "remotion",
            "render",
            composition,
            str(output_file),
            f"--props={props_json}",
        ]

        result = subprocess.run(
            cmd,
            cwd=REMOTION_DIR,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None:
            thread.join(timeout=2)
        shutil.rmtree(temp_dir, ignore_errors=True)

    if result.returncode != 0:
        stderr = result.stderr.strip()
        stdout = result.stdout.strip()
        message = stderr or stdout or "Unknown Remotion render error"
        raise RuntimeError(f"Remotion render failed (exit {result.returncode}): {message[-1000:]}")

    if not output_file.exists():
        raise RuntimeError(f"Remotion render completed but output not found: {output_file}")

    return output_file
