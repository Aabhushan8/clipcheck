"""Campaign profile loading + validation (YAML schema)."""
from __future__ import annotations

import logging
import os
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
        if not isinstance(value, expected):
            errors.append(
                f"'{section}.{key}' must be {expected.__name__ if isinstance(expected, type) else 'number'}, "
                f"got {type(value).__name__}."
            )
    for key, (_expected, required) in schema.items():
        if required and key not in mapping:
            errors.append(f"Missing required key '{section}.{key}'.")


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
            if isinstance(d.get("min"), (int, float)) and isinstance(d.get("max"), (int, float)):
                if d["min"] > d["max"]:
                    errors.append("video.duration.min must not be greater than video.duration.max.")
    if isinstance(data.get("caption"), dict):
        _check_section("caption", data["caption"], _CAPTION_SCHEMA, errors)
    c = data.get("caption") or {}
    if isinstance(c.get("min_length"), int) and isinstance(c.get("max_length"), int):
        if c["min_length"] > c["max_length"]:
            errors.append("caption.min_length must not be greater than caption.max_length.")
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
