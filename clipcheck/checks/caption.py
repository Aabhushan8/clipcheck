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
# Every alternative is word-bounded: without that, "paid address" and
# "paid advice" matched "paid ad", and "unpaid partnership" matched
# "paid partnership" — captions with no disclosure passed the check.
# "promotion by" also excludes "self-promotion by …", which is not a
# paid-partnership disclosure.
DISCLOSURE_RE = re.compile(
    r"(?i)(#ad\b|#ads\b|#sponsored\b|#paidpartnership\b"
    r"|\bpaid\s+partnership\b|\bpaid\s+promotion\b|\bpaid\s+ad\b"
    r"|\bsponsored\s+by\b|\badvertisement\b"
    r"|(?<!self-)(?<!self )\bpromotion\s+by\b)",
)

# A disclosure phrase immediately negated ("not an advertisement",
# "not sponsored by anyone", "no paid partnership here") is the opposite
# of a disclosure, so it must not satisfy the check. Anchored to the end
# of the text before the match, so only immediate negation counts —
# "not gonna lie, #ad" still passes.
_NEGATION_RE = re.compile(
    r"(?i)\b(?:not|no|never|isn't|isnt)\s+(?:a\s+|an\s+|the\s+)?$"
)


def _has_disclosure(text: str) -> bool:
    """True if the caption contains a non-negated ad disclosure."""
    for match in DISCLOSURE_RE.finditer(text):
        if not _NEGATION_RE.search(text[:match.start()]):
            return True
    return False


def _norm_tag(tag: str) -> str:
    tag = tag.strip().lower()
    return tag if tag.startswith("#") else f"#{tag}"


def _contains_banned(text: str, phrase: str) -> bool:
    """True if `phrase` appears in `text` as its own word/phrase.

    A plain ``\\b<phrase>\\b`` never matches a phrase that starts or ends
    with punctuation — "#giveaway", "$100 free", "free!", "c++" — because
    there is no word boundary between a space and "#", or between "!"
    and a space, so those banned phrases silently never fired. Guard
    only the edges that are word characters (that is what stops "bot"
    matching inside "robot" or "#giveaway" inside "#giveaways"), and
    let any run of whitespace in the caption stand for the spaces in
    the phrase, so "buy\\nviews" cannot slip past "buy views".
    """
    parts = phrase.split()
    if not parts:
        return False
    core = r"\s+".join(re.escape(part) for part in parts)
    left = r"(?<!\w)" if re.match(r"\w", parts[0]) else ""
    right = r"(?!\w)" if re.search(r"\w$", parts[-1]) else ""
    return re.search(left + core + right, text, re.IGNORECASE) is not None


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

    # --- banned phrases (own-word match, so "bot" does not hit "robot") ---
    for banned in (rules.get("banned_phrases") or []):
        banned_s = str(banned)
        if _contains_banned(text, banned_s):
            outcomes.append(CheckOutcome(f"banned:{banned_s[:40]}", False,
                f"Banned phrase found: \"{banned_s}\".",
                f"Remove the banned phrase \"{banned_s}\" from your caption."))
        else:
            outcomes.append(CheckOutcome(f"banned:{banned_s[:40]}", True,
                "No banned phrases found."))

    # --- ad disclosure ---
    if rules.get("require_ad_disclosure"):
        if _has_disclosure(text):
            outcomes.append(CheckOutcome("ad_disclosure", True,
                "Paid-partnership disclosure detected (#ad or equivalent)."))
        else:
            outcomes.append(CheckOutcome("ad_disclosure", False,
                "No ad disclosure found — campaign requires #ad or equivalent disclosure.",
                "Add #ad (or #sponsored / \"paid partnership\") to your caption."))

    return outcomes
