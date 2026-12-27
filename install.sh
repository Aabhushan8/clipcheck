#!/usr/bin/env bash
# ClipCheck installer: checks prerequisites, creates a local venv, installs deps.
set -euo pipefail

echo "==> Checking prerequisites…"

if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: python3 not found. Install Python 3.9 or newer, then re-run this script."
  exit 1
fi
echo "    python3: $(python3 --version)"

if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v ffprobe >/dev/null 2>&1; then
  echo ""
  echo "ERROR: ffmpeg/ffprobe not found on your PATH. Install it first:"
  echo "  Ubuntu/Debian:  sudo apt update && sudo apt install -y ffmpeg"
  echo "  macOS (brew):   brew install ffmpeg"
  echo "  Windows (winget): winget install --id Gyan.FFmpeg -e"
  echo "  Or grab a static build: https://www.gyan.dev/ffmpeg/builds/ (win) / https://johnvansickle.com/ffmpeg/ (linux)"
  exit 1
fi
echo "    ffmpeg:  $(ffmpeg -version 2>/dev/null | head -n1)"
echo "    ffprobe: $(ffprobe -version 2>/dev/null | head -n1)"

echo ""
echo "==> Creating virtual environment (.venv)…"
# A stale .venv (e.g. carried over inside a zip) has console-script shebangs
# with absolute paths from the machine that built it — always start clean.
if [ -d .venv ]; then
  echo "    (removing existing .venv so paths are rebuilt for this machine…)"
  rm -rf .venv
fi
python3 -m venv .venv

echo "==> Installing Python dependencies…"
.venv/bin/pip install -r requirements.txt

echo ""
echo "==> Done! Try it:"
echo "    ./clipcheck.sh list-campaigns"
echo "    ./clipcheck.sh check --video samples/good_clip.mp4 --caption-file samples/good_caption.txt --campaign iheart-dontlietome"
echo "    ./clipcheck.sh serve   # web UI at http://127.0.0.1:5000"
echo ""
echo "(The launcher works from any folder. Advanced: .venv/bin/python -m clipcheck ... run from this folder.)"
