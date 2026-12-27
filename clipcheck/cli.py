"""ClipCheck command-line interface.

Commands: check, serve, list-campaigns, validate-profile, new-campaign.
"""
from __future__ import annotations

import argparse
import logging
import os
import sys

from clipcheck import __version__
from clipcheck.campaigns import (
    Campaign,
    ProfileError,
    list_campaigns,
    load_campaign,
    validate_profile_file,
)
from clipcheck.checks import caption as caption_checks
from clipcheck.checks import video as video_checks
from clipcheck.checks.report import CheckReport

log = logging.getLogger("clipcheck")

# Exit codes: 0 = check passed / command ok, 1 = check failed, 2 = user/tool error.


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clipcheck",
        description="ClipCheck v1.0 — local pre-flight compliance checker for content-reward clippers.",
    )
    parser.add_argument("--version", action="version", version=f"ClipCheck {__version__}")
    parser.add_argument("--campaigns-dir", default=None,
                        help="Extra directory with custom campaign .yaml profiles.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", help="Check a video + caption against a campaign.")
    p.add_argument("--video", required=True, help="Path to the clip file.")
    p.add_argument("--caption", default="", help="Caption text (or use --caption-file).")
    p.add_argument("--caption-file", default=None, help="File containing the caption text.")
    p.add_argument("--campaign", required=True, help="Campaign name (see list-campaigns).")
    p.add_argument("--format", choices=["text", "json", "html"], default="text",
                   help="Report format (default: text).")
    p.add_argument("--out", default=None, help="Write the report to this file.")

    p = sub.add_parser("serve", help="Start the local web UI.")
    p.add_argument("--port", type=int, default=5000, help="Port to listen on (default: 5000).")

    sub.add_parser("list-campaigns", help="List available campaign profiles.")

    p = sub.add_parser("validate-profile", help="Validate a campaign YAML profile.")
    p.add_argument("profile", help="Path to the .yaml file to validate.")

    p = sub.add_parser("new-campaign", help="Create a starter campaign YAML to edit.")
    p.add_argument("name", help="New campaign key, e.g. brand-x")
    p.add_argument("--out", default=None, help="Write to this path (default: ./<name>.yaml).")

    return parser


def _extra_dirs(args: argparse.Namespace) -> list:
    return [args.campaigns_dir] if getattr(args, "campaigns_dir", None) else []


def run_check(video_path: str, caption_text: str, campaign: Campaign) -> CheckReport:
    """Probe the video and run all checks; returns the report."""
    report = CheckReport(campaign=campaign.name, video_path=video_path, caption=caption_text)
    try:
        meta = video_checks.probe(video_path)
        report.meta = meta
        for outcome in video_checks.run_checks(meta, campaign.video):
            report.add(outcome)
    except (video_checks.DependencyError, video_checks.ProbeError) as exc:
        raise _UserError(str(exc)) from exc
    for outcome in caption_checks.run_checks(caption_text, campaign.caption):
        report.add(outcome)
    return report


def _render(report: CheckReport, fmt: str) -> str:
    if fmt == "json":
        return report.to_json()
    if fmt == "html":
        return report.to_html()
    return report.to_text()


class _UserError(Exception):
    """An expected, user-caused error: print cleanly, no traceback."""


def cmd_check(args: argparse.Namespace) -> int:
    if args.caption_file:
        try:
            with open(args.caption_file, "r", encoding="utf-8") as fh:
                caption_text = fh.read()
        except UnicodeDecodeError as exc:
            raise _UserError(
                f"Cannot read caption file (not valid UTF-8 text): {args.caption_file}"
            ) from exc
        except OSError as exc:
            raise _UserError(f"Cannot read caption file: {exc}") from exc
    else:
        caption_text = args.caption

    try:
        campaign = load_campaign(args.campaign, _extra_dirs(args))
    except ProfileError as exc:
        raise _UserError(str(exc)) from exc

    report = run_check(args.video, caption_text, campaign)
    rendered = _render(report, args.format)
    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(rendered)
        except OSError as exc:
            raise _UserError(f"Cannot write report to {args.out}: {exc}") from exc
        print(f"Report written to {args.out}")
    else:
        print(rendered)
    return 0 if report.passed else 1


def cmd_serve(args: argparse.Namespace) -> int:
    from clipcheck.app import create_app  # noqa: deferred import so CLI stays light
    app = create_app(_extra_dirs(args))
    url = f"http://127.0.0.1:{args.port}"
    print(f"ClipCheck web UI running at {url}")
    print("Press Ctrl+C to stop. Your videos are processed locally and never uploaded.")
    app.run(host="127.0.0.1", port=args.port, debug=False)
    return 0


def cmd_list_campaigns(args: argparse.Namespace) -> int:
    campaigns = list_campaigns(_extra_dirs(args))
    if not campaigns:
        print("No campaign profiles found.")
        return 0
    for c in campaigns:
        print(f"{c.name}\n    {c.description.strip() or '(no description)'}\n")
    return 0


def cmd_validate_profile(args: argparse.Namespace) -> int:
    errors = validate_profile_file(args.profile)
    if errors:
        print(f"INVALID: {args.profile}")
        for err in errors:
            print(f"  - {err}")
        return 1
    print(f"VALID: {args.profile}")
    return 0


_TEMPLATE = """name: {name}
description: Describe this campaign's rules here.
video:
  duration:
    min: 30
    max: 120
  aspect_ratio: "9:16"
  min_width: 720
  min_height: 1280
  max_size_mb: 200
  require_audio: true
  allowed_containers:
    - mp4
    - mov
caption:
  required_hashtags:
    - "#ad"
  required_phrases: []
  banned_phrases: []
  min_length: 20
  max_length: 2200
  require_ad_disclosure: true
"""


def cmd_new_campaign(args: argparse.Namespace) -> int:
    name = args.name.strip().lower().replace(" ", "-")
    if not name or any(ch not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for ch in name):
        raise _UserError("Campaign name must use letters, numbers, dashes or underscores.")
    out = args.out or f"./{name}.yaml"
    if os.path.exists(out):
        raise _UserError(f"File already exists: {out}")
    try:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(_TEMPLATE.format(name=name))
    except OSError as exc:
        raise _UserError(f"Cannot write {out}: {exc}") from exc
    print(f"Created {out}")
    print("Validate it with: python -m clipcheck validate-profile " + out)
    return 0


def main(argv: list | None = None) -> int:
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING,
                        format="clipcheck: %(levelname)s: %(message)s")
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "check":
            return cmd_check(args)
        if args.command == "serve":
            return cmd_serve(args)
        if args.command == "list-campaigns":
            return cmd_list_campaigns(args)
        if args.command == "validate-profile":
            return cmd_validate_profile(args)
        if args.command == "new-campaign":
            return cmd_new_campaign(args)
        raise _UserError(f"Unknown command: {args.command}")
    except _UserError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 2
