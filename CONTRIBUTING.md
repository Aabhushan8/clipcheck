# Contributing to ClipCheck

Thanks for helping clippers ship clips that pass campaign rules first time.

## Quick setup

```bash
bash install.sh
.venv/bin/python -m pytest tests/ -q
```

You need Python 3.9+ and ffmpeg/ffprobe on your PATH.

## Good first contributions

- A new campaign profile in `clipcheck/campaigns/` (copy an existing YAML,
  then run `./clipcheck.sh validate-profile your.yaml`).
- A check with a clear fix suggestion, plus a test that fails without it.
- Docs fixes: if a step confused you, it will confuse the next person too.

## Ground rules

- ClipCheck runs fully locally. No telemetry, no accounts, no network calls
  in checks — please keep it that way.
- Every behaviour change needs a test. The suite generates its own sample
  videos with ffmpeg, so no binary fixtures are committed.
- Keep fix suggestions specific: name the rule, the measured value, and the
  exact change that would pass.
