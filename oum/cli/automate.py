"""
OnceUponMe Movie Reel CLI
===========================
One-command execution of the Movie-Only reel pipeline.

Generates cinematic reel videos from a movie file and a child's name.
All visuals are extracted from the movie — no AI video generation.

Usage:
    python automate.py --movie lion_king.mp4 --name "Aarav"
    python automate.py --movie lion_king.mp4 --name "Aarav" --dry-run
    python automate.py --movie lion_king.mp4 --name "Aarav" --variants 4
    python automate.py --movie lion_king.mp4 --name "Aarav" --resume

Environment Variables (or .env file):
    GEMINI_API_KEY   - For Gemini 1.5 Pro script generation
    ELEVEN_API_KEY   - For ElevenLabs TTS narration
    MONGODB_URI      - MongoDB connection string (optional)
    WEBHOOK_URL      - Webhook URL for notifications (optional)
"""

import sys

from oum.utils.helpers import load_env_file


def parse_cli_args(argv: list[str] | None = None) -> dict:
    """Parse CLI arguments for the movie reel pipeline."""
    import argparse

    if argv is None:
        argv = sys.argv

    parser = argparse.ArgumentParser(
        prog="automate.py",
        description=(
            "OnceUponMe Movie Reel Pipeline — generates cinematic reel "
            "videos from movie files. All visuals extracted from the movie."
        ),
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""\
Examples:
  python automate.py --movie lion_king.mp4 --name "Aarav"
  python automate.py --movie lion_king.mp4 --name "Aarav" --dry-run
  python automate.py --movie lion_king.mp4 --name "Aarav" --variants 4 --resume

Environment variables (or .env file):
  GEMINI_API_KEY   - For Gemini 1.5 Pro script generation
  ELEVEN_API_KEY   - For ElevenLabs TTS narration
  MONGODB_URI      - MongoDB connection string (optional)
  WEBHOOK_URL      - Webhook URL for notifications (optional)
""",
    )

    parser.add_argument(
        "--movie", required=True,
        help="Path to the movie video file",
    )
    parser.add_argument(
        "--name", required=True,
        help="Child's name (required — used in script and CTA)",
    )
    parser.add_argument(
        "--movie-name",
        help="Movie title override (inferred from filename if not provided)",
    )
    parser.add_argument(
        "--variants", type=int, default=3,
        help="Number of variants to generate, 2-4 (default: 3)",
    )
    parser.add_argument(
        "--output-dir", default="output",
        help="Output directory (default: output/)",
    )
    parser.add_argument(
        "--no-db", action="store_true",
        help="Skip MongoDB persistence",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Estimate costs, generate prompts, and exit (no API calls)",
    )
    parser.add_argument(
        "--resume", action="store_true",
        help="Resume from the last checkpoint",
    )
    parser.add_argument(
        "--transition-start",
        type=float,
        default=None,
        help="Manual override for transition start time (in seconds)",
    )
    parser.add_argument(
        "--content-start",
        type=float,
        default=23.0,
        help="Start time for usable movie content (in seconds, default: 23.0)",
    )
    parser.add_argument(
        "--content-end",
        type=float,
        default=None,
        help="End time for usable movie content (in seconds)",
    )

    args = parser.parse_args(argv[1:])

    # Validate child name is not empty
    if not args.name.strip():
        parser.error("--name cannot be empty")

    return {
        "movie_path": args.movie,
        "child_name": args.name.strip(),
        "movie_name": args.movie_name,
        "num_variants": args.variants,
        "output_dir": args.output_dir,
        "save_to_db": not args.no_db,
        "dry_run": args.dry_run,
        "resume": args.resume,
        "transition_start": args.transition_start,
        "content_start": args.content_start,
        "content_end": args.content_end,
    }


def main() -> None:
    """CLI entry point for the OnceUponMe Movie Reel pipeline."""
    load_env_file()

    if len(sys.argv) < 2:
        print(
            "Usage: python automate.py --movie <file> --name <child_name>\n"
            "Run 'python automate.py --help' for full usage.",
            file=sys.stderr,
        )
        sys.exit(1)

    args = parse_cli_args(sys.argv)

    from oum.core.pipeline import run_movie_reel_pipeline

    try:
        result = run_movie_reel_pipeline(
            movie_path=args["movie_path"],
            child_name=args["child_name"],
            movie_name=args["movie_name"],
            output_dir=args["output_dir"],
            num_variants=args["num_variants"],
            save_to_db=args["save_to_db"],
            resume=args["resume"],
            dry_run=args["dry_run"],
            transition_start=args["transition_start"],
            content_start=args["content_start"],
            content_end=args["content_end"],
        )

        if args["dry_run"]:
            sys.exit(0)

        if result.get("status") not in ("success", "partial_success"):
            sys.exit(1)

    except Exception as e:
        print(f"[FATAL] Pipeline failed: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
