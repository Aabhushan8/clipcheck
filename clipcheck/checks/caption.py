"""Caption (post text) checks against a campaign profile.

Checks: required hashtags (case-insensitive), required phrases, banned words/phrases,
min/max caption length, and #ad disclosure detection.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any, Dict, List

from clipcheck.checks.video import CheckOutcome

log = logging.getLogger("clipcheck.caption")

# Detects paid-partnership disclosure: #ad, #sponsored, "paid partnership", etc.
DISCLOSURE_RE = re.compile(
    r"(?i)(#ad\b|#ads\b|#sponsored\b|paid\s+partnership|paid\s+ad|advertisement|promotion\s+by)",
)


def _norm_tag(tag: str) -> str:
    tag = tag.strip().lower()
    return tag if tag.startswith("#") else f"#{tag}"


def run_checks(caption: str, rules: Dict[str, Any]) -> List[CheckOutcome]:
    """Run all configured caption rule checks. `rules` is the `caption:` section of a profile."""
    outcomes: List[CheckOutcome] = []
    text = caption or ""
    lowered = text.lower()
    length = len(text)

    # --- min length ---
    if rules.get("min_length") is not None:
        minimum = int(rules["min_length"])
        if length >= minimum:
            outcomes.append(CheckOutcome("caption_min_length", True,
                f"Caption length {length} chars ≥ {minimum}."))
        else:
            outcomes.append(CheckOutcome("caption_min_length", False,
                f"Caption is {length} chars — needs at least {minimum}.",
                f"Write a longer caption (at least {minimum} characters)."))

    # --- max length ---
    if rules.get("max_length") is not None:
        maximum = int(rules["max_length"])
        if length <= maximum:
            outcomes.append(CheckOutcome("caption_max_length", True,
                f"Caption length {length} chars ≤ {maximum}."))
        else:
            outcomes.append(CheckOutcome("caption_max_length", False,
                f"Caption is {length} chars — limit is {maximum}.",
                f"Shorten the caption to {maximum} characters or fewer."))

    # --- required hashtags (case-insensitive) ---
    for tag in (rules.get("required_hashtags") or []):
        wanted = _norm_tag(str(tag))
        pattern = re.compile(re.escape(wanted) + r"(?![A-Za-z0-9_])", re.IGNORECASE)
        if pattern.search(text):
            outcomes.append(CheckOutcome(f"hashtag:{wanted}", True,
                f"Required hashtag {wanted} found."))
        else:
            outcomes.append(CheckOutcome(f"hashtag:{wanted}", False,
                f"Missing required hashtag {wanted}.",
                f"Add the hashtag {wanted} to your caption."))

    # --- required phrases ---
    for phrase in (rules.get("required_phrases") or []):
        phrase_s = str(phrase)
        if phrase_s.lower() in lowered:
            outcomes.append(CheckOutcome(f"phrase:{phrase_s[:40]}", True,
                f"Required phrase found: \"{phrase_s[:60]}\"."))
        else:
            outcomes.append(CheckOutcome(f"phrase:{phrase_s[:40]}", False,
                f"Missing required phrase: \"{phrase_s}\".",
                f"Include this exact phrase in your caption: \"{phrase_s}\"."))

    # --- banned phrases (word-boundary match to avoid false hits like "bot" in "robot") ---
    for banned in (rules.get("banned_phrases") or []):
        banned_s = str(banned)
        if re.search(r"(?i)\b" + re.escape(banned_s) + r"\b", text):
            outcomes.append(CheckOutcome(f"banned:{banned_s[:40]}", False,
                f"Banned phrase found: \"{banned_s}\".",
                f"Remove the banned phrase \"{banned_s}\" from your caption."))
        else:
            outcomes.append(CheckOutcome(f"banned:{banned_s[:40]}", True,
                "No banned phrases found."))

    # --- ad disclosure ---
    if rules.get("require_ad_disclosure"):
        if DISCLOSURE_RE.search(text):
            outcomes.append(CheckOutcome("ad_disclosure", True,
                "Paid-partnership disclosure detected (#ad or equivalent)."))
        else:
            outcomes.append(CheckOutcome("ad_disclosure", False,
                "No ad disclosure found — campaign requires #ad or equivalent disclosure.",
                "Add #ad (or #sponsored / \"paid partnership\") to your caption."))

    return outcomes
