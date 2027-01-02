# Changelog

All notable changes to ClipCheck.

## [Unreleased]

### Fixed
- Banned phrases that start or end with punctuation now actually match.
  The matcher wrapped every phrase in word boundaries (`\b…\b`), which
  never match next to punctuation, so a campaign banning `#giveaway`,
  `$100 free`, `free!`, or `c++` silently let every caption through.
  Only word-character edges are guarded now — `bot` still does not hit
  `robot`, and `#giveaway` does not hit `#giveaways` — and extra spaces,
  tabs, or a line break inside a banned phrase (`buy\nviews`) no longer
  evade the check.
- Ad-disclosure detection no longer passes captions that disclose nothing.
  The matcher substring-searched the caption, so "paid address" and
  "paid advice" counted as "paid ad", "unpaid partnership" counted as
  "paid partnership", and "self-promotion by me" counted as a promotion
  disclosure. Every disclosure phrase is now word-bounded, an immediately
  negated phrase ("not an advertisement", "not sponsored by anyone",
  "no paid partnership here") no longer satisfies the check, and common
  labels that previously read as missing disclosure are now recognised:
  "sponsored by …", "paid promotion", and `#paidpartnership`.
- Campaign profile validation now rejects well-typed but nonsense values
  that previously passed and then silently always-passed, always-failed, or
  crashed a check: negative/zero limits, booleans where numbers belong
  (`min_width: true`), malformed aspect ratios (`"9:0"` crashed the aspect
  check with a division by zero), empty banned/required phrases, hashtags
  with spaces, and containers written as `".mp4"`. `validate-profile`
  explains each one.

## [1.0.0] — 2026-10-18

Initial release.

### Added
- `check` command: validate a video file + caption against a campaign rule profile
  (exit codes 0 = PASS, 1 = FAIL, 2 = error), with text/HTML/JSON report output.
- `serve` command: local web UI — upload clip, paste caption, pick campaign, get a
  pass/fail report with specific fix suggestions; download report as HTML or JSON.
- `list-campaigns`, `validate-profile`, and `new-campaign` (interactive campaign
  profile builder) commands.
- 4 built-in campaign profiles: `whop-generic`, `vyro-generic`,
  `iheart-dontlietome` (real campaign brief), `clipster-generic`.
- Video checks via ffprobe: duration, aspect ratio/resolution, file size, audio
  track, container/codec allowlist.
- Caption checks: required hashtags (case-insensitive), required phrases, banned
  words/phrases, min/max length, `#ad` disclosure detection.
- `install.sh` with ffmpeg/Python preflight checks and per-OS install hints;
  `clipcheck.sh` / `clipcheck.bat` launchers.
- Sample clips + captions (passing and failing) under `samples/`.
- Docs: README, USER_GUIDE, FAQ, LICENSE (EULA).

### Fixed (during QA, before release)
- Web download buttons returned HTTP 500 on some reports — fixed.
- Binary/non-UTF8 caption files and profiles now produce clean errors, not tracebacks.
- Temporary upload files are always deleted after a web check.
- Very long captions via the web UI are handled instead of rejected with a confusing error.
- Flask secret key is now random per start (overridable via environment variable).
