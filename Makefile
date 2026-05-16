# OnceUponMe Movie Reel Pipeline (Movie-Only Engine)
# Usage: make <target> MOVIE=movie.mp4 NAME="Aarav"

MOVIE   ?= movie.mp4
NAME    ?= Child
OUTPUT  ?= output
VARIANTS ?= 3
VENV      = .venv
PYTHON    = $(VENV)/bin/python3
PIP       = $(VENV)/bin/pip

.PHONY: help setup dry-run run resume clean-lock clean-output logs runs

help:
	@echo "OnceUponMe Movie Reel Pipeline (Movie-Only)"
	@echo ""
	@echo "Usage:"
	@echo "  make setup              Install dependencies"
	@echo "  make dry-run            Estimate cost without spending credits"
	@echo "  make run                Run the full pipeline"
	@echo "  make resume             Resume a failed run"
	@echo "  make runs               List all pipeline runs"
	@echo "  make logs               Tail the pipeline log"
	@echo "  make clean-lock         Remove stale lock file"
	@echo "  make clean-output       Delete all output files (DESTRUCTIVE)"
	@echo ""
	@echo "Example:"
	@echo "  make run MOVIE=lion_king.mp4 NAME=\"Aarav\""
	@echo "  make dry-run MOVIE=lion_king.mp4 NAME=\"Aarav\""

setup:
	python3 -m venv $(VENV)
	$(PIP) install -r requirements.txt
	@echo "Setup complete. Copy .env.example to .env and fill in your keys."
	cp -n .env.example .env 2>/dev/null || true

dry-run:
	$(PYTHON) automate.py --movie $(MOVIE) --name "$(NAME)" --variants $(VARIANTS) --output-dir $(OUTPUT) --dry-run

run:
	$(PYTHON) automate.py --movie $(MOVIE) --name "$(NAME)" --variants $(VARIANTS) --output-dir $(OUTPUT)

run-no-db:
	$(PYTHON) automate.py --movie $(MOVIE) --name "$(NAME)" --variants $(VARIANTS) --output-dir $(OUTPUT) --no-db

resume:
	$(PYTHON) automate.py --movie $(MOVIE) --name "$(NAME)" --variants $(VARIANTS) --output-dir $(OUTPUT) --resume

runs:
	$(PYTHON) view_runs.py $(OUTPUT)

logs:
	tail -f pipeline.log

clean-lock:
	@rm -f .pipeline.lock
	@echo "Lock file removed."

clean-output:
	@echo "WARNING: This will delete all files in $(OUTPUT)/"
	@read -p "Are you sure? [y/N] " confirm && [ "$$confirm" = "y" ] \
		|| (echo "Cancelled." && exit 1)
	rm -rf $(OUTPUT)/
	@echo "Output directory cleared."
