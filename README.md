# ClipCheck v1.0 🎬

A **local** pre-flight compliance checker for content-reward clippers (Whop, Vyro,
Clipster-style campaigns). Check your clip + caption against a campaign's rules
*before* you post — get a pass/fail report with exact fix suggestions.
Your video never leaves your machine: no accounts, no uploads, no telemetry.

## Prerequisites

- Python 3.9+
- **ffmpeg + ffprobe** (system dependency, used to inspect videos). Install:
  - Ubuntu/Debian: `sudo apt update && sudo apt install -y ffmpeg`
  - macOS: `brew install ffmpeg`
  - Windows: `winget install --id Gyan.FFmpeg -e`
  - Or a static build: https://www.gyan.dev/ffmpeg/builds/ (win) · https://johnvansickle.com/ffmpeg/ (linux)

## One-command install

```bash
bash install.sh          # checks Python/ffmpeg, creates .venv, installs deps
chmod +x clipcheck.sh    # (Linux/macOS) make the launcher executable
```

It creates a `.venv` in the product folder (no system changes) and installs the
Python dependencies from `requirements.txt`.

All commands below use `./clipcheck.sh`, which works from **any folder**
(Windows: use `clipcheck.bat` instead). Advanced users can also run
`.venv/bin/python -m clipcheck ...` directly from inside the product folder.

## Quick start (CLI)

```bash
# 1. See available campaign profiles
./clipcheck.sh list-campaigns

# 2. Generate the sample clips locally, then check one
bash samples/make_samples.sh
./clipcheck.sh check \
  --video samples/good_clip.mp4 \
  --caption-file samples/good_caption.txt \
  --campaign iheart-dontlietome

# 3. Try the failing sample — see named failures + fixes
./clipcheck.sh check \
  --video samples/bad_clip.mp4 \
  --caption-file samples/bad_caption.txt \
  --campaign iheart-dontlietome

# 4. Export an HTML or JSON report
./clipcheck.sh check --video myclip.mp4 --caption "My post #ad #DontLieToMe" \
  --campaign iheart-dontlietome --format html --out report.html
```

Exit codes: `0` = PASS, `1` = FAIL (fix the flagged items), `2` = error (bad input etc.).

## Web UI (no technical skills needed)

```bash
./clipcheck.sh serve            # opens nothing; visit http://127.0.0.1:5000
./clipcheck.sh serve --port 8080
```

Pick a campaign → choose your video → paste your caption → get a green/red report
with fix suggestions and download buttons (HTML / JSON).

## Campaign profiles

Ship-ready presets live in `clipcheck/campaigns/*.yaml`:
`whop-generic`, `vyro-generic`, `iheart-dontlietome`, `clipster-generic`.

Add your own:

```bash
./clipcheck.sh new-campaign my-brand        # creates my-brand.yaml to edit
./clipcheck.sh validate-profile my-brand.yaml
./clipcheck.sh check --video x.mp4 --caption "..." --campaign my-brand \
  --campaigns-dir .
```

Profile schema (`name`, `description`, `video{...}`, `caption{...}`) is documented in
`clipcheck/campaigns/README.md`; each shipped YAML is also self-explanatory, and
`validate-profile` explains every error it finds.

## Privacy

- No network calls. No telemetry. No accounts.
- The video is read locally by `ffprobe`; the web UI processes uploads in a temp
  file on your own machine and deletes it after the check.

## Troubleshooting

| Problem | Fix |
|---|---|
| `ffmpeg/ffprobe is required but was not found` | Install ffmpeg (see Prerequisites) |
| `Not a readable video file` | File is corrupt or not a video — re-export it |
| `Unknown campaign 'x'` | Run `list-campaigns` for exact names (case-sensitive) |
| `INVALID: my.yaml` | Read the listed errors; fix the YAML and re-validate |

## License

MIT — see [LICENSE](LICENSE). Built by [Aabhushan Ghimire](https://github.com/Aabhushan8)
in Kathmandu, Nepal. Issues and pull requests welcome; see
[CONTRIBUTING.md](CONTRIBUTING.md).
