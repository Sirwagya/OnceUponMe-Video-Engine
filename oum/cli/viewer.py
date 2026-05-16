"""
OnceUponMe Pipeline — Run History Viewer
=========================================
Displays a table of all past pipeline runs from runs_index.jsonl.

Usage:
    python view_runs.py                     # Show last 20 runs
    python view_runs.py --limit 5           # Show last 5 runs
    python view_runs.py --status success    # Filter by status
    python view_runs.py --output output/    # Custom output directory
    python view_runs.py --detail <run_id>   # Show full manifest for a run
"""

import sys
import json
from pathlib import Path
from datetime import datetime


def load_runs(output_dir: str = "output",
              limit: int = 20,
              status_filter: str | None = None) -> list[dict]:
    index_file = Path(output_dir) / "runs_index.jsonl"
    if not index_file.exists():
        return []
    runs = []
    for line in index_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            runs.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    # Newest first
    runs.reverse()
    if status_filter:
        runs = [r for r in runs if r.get("status") == status_filter]
    return runs[:limit]


def format_status(status: str) -> str:
    icons = {
        "success":           "OK ",
        "partial_success":   "PTL",
        "failed_validation": "VAL",
        "failed_prompts":    "GPT",
        "failed_extraction": "EXT",
        "failed_stitch":     "FFM",
        "failed":            "ERR",
    }
    return icons.get(status, "???")


def show_table(runs: list[dict]) -> None:
    if not runs:
        print("No runs found.")
        return

    header = f"{'STATUS':<6}  {'RUN ID':<10}  {'TIMESTAMP':<17}  OUTPUT DIR"
    print(header)
    print("-" * len(header))

    for r in runs:
        ts_raw = r.get("run_timestamp", "")
        try:
            ts = datetime.strptime(ts_raw, "%Y%m%d_%H%M%S").strftime("%Y-%m-%d %H:%M")
        except Exception:
            ts = ts_raw[:17]

        status  = format_status(r.get("status", "???"))
        run_id  = r.get("run_id", "")[:8]
        out_dir = r.get("output_dir", "")

        print(f"{status:<6}  {run_id:<10}  {ts:<17}  {out_dir}")

    print()
    print("Status codes: OK=success  PTL=partial  VAL=validation  GPT=prompt gen  "
          "EXT=clip extraction  FFM=ffmpeg stitch  ERR=error")


def show_detail(output_dir: str, run_id: str) -> None:
    runs_dir = Path(output_dir)
    # Find matching run folder
    matches = [d for d in runs_dir.iterdir()
               if d.is_dir() and run_id in d.name]
    if not matches:
        print(f"No run folder found matching ID: {run_id}")
        return
    manifest_file = matches[0] / "manifest.json"
    if not manifest_file.exists():
        print(f"manifest.json not found in {matches[0]}")
        return
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    print(json.dumps(manifest, indent=2, default=str))


def main() -> None:
    args = sys.argv[1:]
    output_dir    = "output"
    limit         = 20
    status_filter = None
    detail_id     = None

    i = 0
    while i < len(args):
        if args[i] == "--limit" and i + 1 < len(args):
            limit = int(args[i + 1]); i += 2
        elif args[i] == "--status" and i + 1 < len(args):
            status_filter = args[i + 1]; i += 2
        elif args[i] == "--output" and i + 1 < len(args):
            output_dir = args[i + 1]; i += 2
        elif args[i] == "--detail" and i + 1 < len(args):
            detail_id = args[i + 1]; i += 2
        else:
            i += 1

    if detail_id:
        show_detail(output_dir, detail_id)
    else:
        runs = load_runs(output_dir, limit, status_filter)
        show_table(runs)


if __name__ == "__main__":
    main()
