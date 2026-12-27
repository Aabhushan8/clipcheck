# ClipCheck v1.0 — User Guide

ClipCheck is a **pre-flight compliance checker** for content-reward clippers. Before you
post a clip to a Whop, Vyro, or Clipster-style campaign, ClipCheck verifies your video
file and caption against that campaign's rules — and tells you exactly what to fix.
Your video never leaves your computer.

## 1. Install (one time, ~2 minutes)

**You need:** Python 3.9+ and ffmpeg.

| OS | Install ffmpeg |
|----|----------------|
| Windows | Download a static build from gyan.dev/ffmpeg/builds, unzip, add the `bin` folder to PATH — or `winget install ffmpeg` |
| Mac | `brew install ffmpeg` |
| Linux | `sudo apt install ffmpeg` (Debian/Ubuntu) |

Then:

```bash
cd clipcheck-1.0.0
bash install.sh        # Windows: run install.bat equivalent steps in README
```

`install.sh` checks Python, pip and ffmpeg, creates an isolated environment, and
installs the app. If something is missing it tells you exactly what to install.

## 2. Quick start — web app (easiest)

```bash
bash clipcheck.sh serve     # Windows: clipcheck.bat serve
```

Open the address it prints (usually http://127.0.0.1:5000) in your browser:

1. Pick your **campaign** from the dropdown (or add your own — see §4).
2. **Upload your clip** (the finished .mp4 you're about to post).
3. **Paste your caption** exactly as you'll post it.
4. Click **Check my clip**.

Green banner = ready to post. Red banner = fix the listed items first — each one
tells you exactly what's wrong and how to fix it. Download the report as HTML or
JSON for your records.

## 3. Command line (for batch checking)

```bash
bash clipcheck.sh check --video myclip.mp4 --caption-file caption.txt --campaign vyro-generic
bash clipcheck.sh check --video myclip.mp4 --caption "My caption #ad #SomeTag" --campaign whop-generic --format html --out report.html
bash clipcheck.sh list-campaigns
```

Exit codes: `0` = PASS, `1` = FAIL (see the listed fixes), `2` = error (bad file, unknown campaign…).

## 4. Campaigns

Four rule profiles ship with ClipCheck:

- `whop-generic` — typical Whop content-reward rules
- `vyro-generic` — typical Vyro campaign rules
- `iheart-dontlietome` — a real campaign brief (30s minimum, `#DontLieToMe` + `#ad`, mandatory caption line)
- `clipster-generic` — typical Clipster-style rules

**Add your own campaign:**

```bash
bash clipcheck.sh new-campaign
```

It asks you questions (min duration, required hashtags, banned words…) and writes a
rule file. Or copy one of the `.yaml` files in `clipcheck/campaigns/` and edit it —
the format is documented in `clipcheck/campaigns/README.md`. Validate it with:

```bash
bash clipcheck.sh validate-profile my-campaign.yaml
```

## 5. What ClipCheck checks

**Video:** duration (min/max), aspect ratio & resolution (e.g. 9:16, ≥720×1280),
file size cap, audio track present, allowed container/codec.
**Caption:** required hashtags (case-insensitive), required phrases, banned
words/phrases, min/max length, ad-disclosure (`#ad`) detection.

## 6. Troubleshooting

- `ffmpeg not found` → install ffmpeg (table above), close and reopen your terminal, run `install.sh` again.
- `Not a readable video file` → the file is corrupt or isn't actually a video. Export it again from your editor.
- `Unknown campaign 'xyz'` → run `list-campaigns`; names must match exactly.
- The web app says "address already in use" → something else uses port 5000; run `bash clipcheck.sh serve --port 5050`.
- A check fails but your campaign doesn't actually require it → your campaign's rules changed; edit the `.yaml` profile (see §4).

## 7. Privacy

Everything runs on your machine. No account, no uploads, no tracking. The temporary
copy of your video used during a web check is deleted immediately afterwards.
