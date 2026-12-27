"""Session fixtures: generate real test videos with ffmpeg."""
import os
import subprocess
import sys

import pytest

# Make the product package importable from the tests tree.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

FIX_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def _gen(name, args):
    path = os.path.join(FIX_DIR, name)
    if os.path.isfile(path):
        return path
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + args + [path]
    subprocess.run(cmd, check=True, timeout=180)
    return path


@pytest.fixture(scope="session")
def fixtures():
    os.makedirs(FIX_DIR, exist_ok=True)
    vid = ["-f", "lavfi", "-i", "testsrc=size=720x1280:rate=15:duration={d}",
           "-f", "lavfi", "-i", "sine=frequency=440:duration={d}",
           "-c:v", "libx264", "-preset", "veryfast", "-b:v", "120k",
           "-c:a", "aac", "-b:a", "48k", "-shortest"]
    paths = {}
    paths["good"] = _gen("good_9x16.mp4", [p.format(d=35) for p in vid])
    paths["too_short"] = _gen("too_short.mp4", [p.format(d=20) for p in vid])
    paths["wrong_aspect"] = _gen(
        "wrong_aspect.mp4",
        ["-f", "lavfi", "-i", "testsrc=size=1280x720:rate=15:duration=35",
         "-f", "lavfi", "-i", "sine=frequency=440:duration=35",
         "-c:v", "libx264", "-preset", "veryfast", "-b:v", "120k",
         "-c:a", "aac", "-b:a", "48k", "-shortest"])
    paths["no_audio"] = _gen(
        "no_audio.mp4",
        ["-f", "lavfi", "-i", "testsrc=size=720x1280:rate=15:duration=35",
         "-c:v", "libx264", "-preset", "veryfast", "-b:v", "120k", "-an"])
    corrupt = os.path.join(FIX_DIR, "corrupt.mp4")
    if not os.path.isfile(corrupt):
        with open(corrupt, "wb") as fh:
            fh.write(os.urandom(64 * 1024))
    paths["corrupt"] = corrupt
    txt = os.path.join(FIX_DIR, "not_video.txt")
    if not os.path.isfile(txt):
        with open(txt, "w", encoding="utf-8") as fh:
            fh.write("this is a text file, not a video\n")
    paths["not_video"] = txt
    # sparse 2 GiB file: probes fast, tests huge-file handling
    big = os.path.join(FIX_DIR, "huge.bin")
    if not os.path.isfile(big):
        with open(big, "wb") as fh:
            fh.truncate(2 * 1024 * 1024 * 1024)
    paths["huge"] = big
    return paths


GOOD_CAPTION = ("This dating story is WILD 😂 You won't believe what Lisa said! "
                "#DontLieToMe #ad Don't Lie To Me, an iHeart podcast — new episodes weekly!")
BAD_CAPTION = "funny clip lol buy views"


@pytest.fixture(scope="session")
def campaign():
    """Load the real iheart-dontlietome profile for e2e tests."""
    from clipcheck.campaigns import load_campaign
    return load_campaign("iheart-dontlietome")
