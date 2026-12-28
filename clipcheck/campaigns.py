"""Campaign profile loading + validation (YAML schema)."""
from __future__ import annotations

import logging
import math
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

import yaml

log = logging.getLogger("clipcheck.campaigns")

CAMPAIGN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "campaigns")


class ProfileError(Exception):
    """Raised when a campaign YAML profile is malformed."""


# schema: key -> (expected python types, required?)
_TOP_SCHEMA: Dict[str, Tuple[Any, bool]] = {
    "name": (str, True),
    "description": (str, False),
    "video": (dict, False),
    "caption": (dict, False),
}
_VIDEO_SCHEMA: Dict[str, Tuple[Any, bool]] = {
    "duration": (dict, False),
    "aspect_ratio": (str, False),
    "min_width": (int, False),
    "min_height": (int, False),
    "max_size_mb": ((int, float), False),
    "require_audio": (bool, False),
    "allowed_containers": (list, False),
}
_DURATION_SCHEMA: Dict[str, Tuple[Any, bool]] = {
    "min": ((int, float), False),
    "max": ((int, float), False),
}
_CAPTION_SCHEMA: Dict[str, Tuple[Any, bool]] = {
    "required_hashtags": (list, False),
    "required_phrases": (list, False),
    "banned_phrases": (list, False),
    "min_length": (int, False),
    "max_length": (int, False),
    "require_ad_disclosure": (bool, False),
}


@dataclass
class Campaign:
    name: str
    description: str
    video: Dict[str, Any] = field(default_factory=dict)
    caption: Dict[str, Any] = field(default_factory=dict)


def _check_section(section: str, mapping: Dict[str, Any],
                   schema: Dict[str, Tuple[Any, bool]], errors: List[str]) -> None:
    if not isinstance(mapping, dict):
        errors.append(f"'{section}' must be a mapping, got {type(mapping).__name__}.")
        return
    for key, value in mapping.items():
        if key not in schema:
            errors.append(f"Unknown key '{section}.{key}'. Allowed: {', '.join(sorted(schema))}.")
            continue
        expected, _required = schema[key]
        # bool is a subclass of int: `min_width: true` must not pass as 1.
        if isinstance(value, bool) and expected is not bool:
            errors.append(
                f"'{section}.{key}' must be {expected.__name__ if isinstance(expected, type) else 'number'}, "
                "got bool."
            )
        elif not isinstance(value, expected):
            errors.append(
                f"'{section}.{key}' must be {expected.__name__ if isinstance(expected, type) else 'number'}, "
                f"got {type(value).__name__}."
            )
    for key, (_expected, required) in schema.items():
        if required and key not in mapping:
            errors.append(f"Missing required key '{section}.{key}'.")


_ASPECT_RE = re.compile(r"^\s*[1-9]\d*\s*:\s*[1-9]\d*\s*$")
_HASHTAG_RE = re.compile(r"^#?\w+$", re.UNICODE)
_CONTAINER_RE = re.compile(r"^[A-Za-z0-9]+$")


def _is_number(value: Any) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def _check_number(section: str, key: str, value: Any, errors: List[str],
                  *, minimum: float, exclusive: bool = False) -> None:
    """Reject limits that would make a check always pass or always fail."""
    if not _is_number(value):
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            errors.append(f"'{section}.{key}' must be a finite number, got {value}.")
        return  # wrong type already reported by _check_section
    if (exclusive and value <= minimum) or (not exclusive and value < minimum):
        bound = f"greater than {minimum:g}" if exclusive else f"at least {minimum:g}"
        errors.append(f"'{section}.{key}' must be {bound}, got {value}.")


def _check_string_list(section: str, key: str, value: Any, errors: List[str],
                       pattern: Any = None, hint: str = "") -> None:
    if not isinstance(value, list):
        return  # wrong type already reported by _check_section
    for item in value:
        if not isinstance(item, str) or not item.strip():
            errors.append(
                f"'{section}.{key}' entries must be non-empty strings, got {item!r}.")
        elif pattern is not None and not pattern.match(item.strip()):
            errors.append(f"'{section}.{key}' entry {item!r} is not valid{hint}.")


def _check_values(data: Dict[str, Any], errors: List[str]) -> None:
    """Value-level checks beyond types: a well-typed but nonsense limit
    (negative size cap, aspect_ratio '9:0', empty banned phrase) otherwise
    passes validation and then silently always-passes, always-fails, or
    crashes the check it configures."""
    name = data.get("name")
    if isinstance(name, str) and not name.strip():
        errors.append("'profile.name' must not be empty.")

    video = data.get("video") if isinstance(data.get("video"), dict) else {}
    aspect = video.get("aspect_ratio")
    if isinstance(aspect, str) and not _ASPECT_RE.match(aspect):
        errors.append(
            f"'video.aspect_ratio' must look like '9:16' (two positive whole "
            f"numbers), got {aspect!r}.")
    _check_number("video", "min_width", video.get("min_width"), errors,
                  minimum=0, exclusive=True)
    _check_number("video", "min_height", video.get("min_height"), errors,
                  minimum=0, exclusive=True)
    _check_number("video", "max_size_mb", video.get("max_size_mb"), errors,
                  minimum=0, exclusive=True)
    _check_string_list("video", "allowed_containers",
                       video.get("allowed_containers"), errors,
                       pattern=_CONTAINER_RE,
                       hint=" — use a container name like 'mp4', without a dot")
    duration = video.get("duration") if isinstance(video.get("duration"), dict) else {}
    _check_number("video.duration", "min", duration.get("min"), errors, minimum=0)
    _check_number("video.duration", "max", duration.get("max"), errors,
                  minimum=0, exclusive=True)

    caption = data.get("caption") if isinstance(data.get("caption"), dict) else {}
    _check_number("caption", "min_length", caption.get("min_length"), errors,
                  minimum=0)
    _check_number("caption", "max_length", caption.get("max_length"), errors,
                  minimum=0, exclusive=True)
    _check_string_list("caption", "required_hashtags",
                       caption.get("required_hashtags"), errors,
                       pattern=_HASHTAG_RE,
                       hint=" — use a single hashtag like '#ad' (no spaces)")
    _check_string_list("caption", "required_phrases",
                       caption.get("required_phrases"), errors)
    _check_string_list("caption", "banned_phrases",
                       caption.get("banned_phrases"), errors)


def validate_profile_data(data: Any) -> List[str]:
    """Return a list of human-readable errors for parsed YAML data (empty = valid)."""
    errors: List[str] = []
    if not isinstance(data, dict):
        return [f"Profile must be a mapping at the top level, got {type(data).__name__}."]
    _check_section("profile", data, _TOP_SCHEMA, errors)
    if isinstance(data.get("video"), dict):
        _check_section("video", data["video"], _VIDEO_SCHEMA, errors)
        if isinstance(data["video"].get("duration"), dict):
            _check_section("video.duration", data["video"]["duration"], _DURATION_SCHEMA, errors)
            d = data["video"]["duration"]
            if _is_number(d.get("min")) and _is_number(d.get("max")):
                if d["min"] > d["max"]:
                    errors.append("video.duration.min must not be greater than video.duration.max.")
    if isinstance(data.get("caption"), dict):
        _check_section("caption", data["caption"], _CAPTION_SCHEMA, errors)
    c = data.get("caption") or {}
    if _is_number(c.get("min_length")) and _is_number(c.get("max_length")):
        if c["min_length"] > c["max_length"]:
            errors.append("caption.min_length must not be greater than caption.max_length.")
    _check_values(data, errors)
    if not data.get("video") and not data.get("caption"):
        errors.append("Profile has no 'video' or 'caption' rules — it would check nothing.")
    return errors


def validate_profile_file(path: str) -> List[str]:
    """Validate a YAML file on disk; catches YAML syntax errors too."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
    except FileNotFoundError:
        return [f"Profile file not found: {path}"]
    except yaml.YAMLError as exc:
        return [f"Invalid YAML in {path}: {exc}"]
    except UnicodeDecodeError as exc:
        return [f"Profile file is not valid UTF-8 text: {path} ({exc})"]
    except OSError as exc:
        return [f"Cannot read profile file {path}: {exc}"]
    if data is None:
        return [f"Profile file is empty: {path}"]
    return validate_profile_data(data)


def load_campaign(name: str, extra_dirs: List[str] | None = None) -> Campaign:
    """Load a campaign by name from shipped profiles (+ optional extra dirs)."""
    search_dirs = [CAMPAIGN_DIR] + list(extra_dirs or [])
    tried: List[str] = []
    for directory in search_dirs:
        path = os.path.join(directory, f"{name}.yaml")
        tried.append(path)
        if os.path.isfile(path):
            errors = validate_profile_file(path)
            if errors:
                raise ProfileError(
                    f"Campaign profile '{name}' is invalid:\n  - " + "\n  - ".join(errors))
            with open(path, "r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh)
            return Campaign(
                name=str(data.get("name") or name),
                description=str(data.get("description") or ""),
                video=dict(data.get("video") or {}),
                caption=dict(data.get("caption") or {}),
            )
    raise ProfileError(f"Unknown campaign '{name}'. Tried: {', '.join(tried)}")


def list_campaigns(extra_dirs: List[str] | None = None) -> List[Campaign]:
    """List all loadable campaigns, skipping broken ones (logged)."""
    found: Dict[str, Campaign] = {}
    for directory in [CAMPAIGN_DIR] + list(extra_dirs or []):
        if not os.path.isdir(directory):
            continue
        for fname in sorted(os.listdir(directory)):
            if not fname.endswith(".yaml"):
                continue
            key = fname[:-5]
            try:
                found[key] = load_campaign(key, extra_dirs=[directory])
            except ProfileError as exc:
                log.warning("Skipping broken campaign profile %s: %s", fname, exc)
    return list(found.values())
