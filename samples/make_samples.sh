#!/usr/bin/env bash
# Generate the two sample clips locally (no binaries in the repo).
set -euo pipefail
cd "$(dirname "$0")"

# Good clip: 9:16, 35s, with audio.
ffmpeg -y -loglevel error \
  -f lavfi -i testsrc=size=720x1280:rate=15:duration=35 \
  -f lavfi -i sine=frequency=440:duration=35 \
  -c:v libx264 -preset veryfast -b:v 120k -c:a aac -b:a 48k -shortest \
  good_clip.mp4

# Bad clip: landscape, too short, no audio.
ffmpeg -y -loglevel error \
  -f lavfi -i testsrc=size=1280x720:rate=15:duration=10 \
  -c:v libx264 -preset veryfast -b:v 120k -an \
  bad_clip.mp4

echo "Wrote good_clip.mp4 and bad_clip.mp4"
