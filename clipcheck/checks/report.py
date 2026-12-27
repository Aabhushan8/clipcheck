"""Result model, pass/fail aggregation, fix suggestions, HTML/JSON export."""
from __future__ import annotations

import html
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List

from clipcheck.checks.video import CheckOutcome, VideoMeta

log = logging.getLogger("clipcheck.report")


@dataclass
class CheckReport:
    campaign: str
    video_path: str
    passed: bool = True
    outcomes: List[CheckOutcome] = field(default_factory=list)
    meta: VideoMeta | None = None
    caption: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def add(self, outcome: CheckOutcome) -> None:
        self.outcomes.append(outcome)
        if not outcome.passed:
            self.passed = False

    @property
    def failures(self) -> List[CheckOutcome]:
        return [o for o in self.outcomes if not o.passed]

    @property
    def fixes(self) -> List[str]:
        return [o.fix for o in self.failures if o.fix]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "clipcheck_version": "1.0.0",
            "created_at": self.created_at,
            "campaign": self.campaign,
            "video": self.video_path,
            "caption_length": len(self.caption),
            "passed": self.passed,
            "summary": {
                "total": len(self.outcomes),
                "passed": sum(1 for o in self.outcomes if o.passed),
                "failed": len(self.failures),
            },
            "video_meta": {
                "duration_s": self.meta.duration_s if self.meta else None,
                "resolution": f"{self.meta.width}x{self.meta.height}" if self.meta and self.meta.width else None,
                "aspect_ratio": self.meta.aspect_label if self.meta else None,
                "has_audio": self.meta.has_audio if self.meta else None,
                "container": self.meta.container if self.meta else None,
                "size_mb": self.meta.size_mb if self.meta else None,
            },
            "checks": [
                {"name": o.name, "passed": o.passed, "detail": o.detail, "fix": o.fix}
                for o in self.outcomes
            ],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    def to_text(self) -> str:
        lines = [
            f"ClipCheck report — campaign '{self.campaign}'",
            f"Video: {self.video_path}",
            f"Result: {'PASS' if self.passed else 'FAIL'} "
            f"({sum(1 for o in self.outcomes if o.passed)}/{len(self.outcomes)} checks passed)",
            "",
        ]
        for o in self.outcomes:
            lines.append(f"[{'PASS' if o.passed else 'FAIL'}] {o.name}: {o.detail}")
            if not o.passed and o.fix:
                lines.append(f"        FIX: {o.fix}")
        return "\n".join(lines)

    def to_html(self) -> str:
        banner = ("pass-banner", "PASS — ready to post ✅") if self.passed else (
            "fail-banner", "FAIL — fix the items below before posting ❌")
        rows = []
        for o in self.outcomes:
            cls = "pass" if o.passed else "fail"
            fix = f"<div class='fix'>FIX: {html.escape(o.fix)}</div>" if o.fix else ""
            rows.append(
                f"<div class='check {cls}'>"
                f"<span class='badge'>{ 'PASS' if o.passed else 'FAIL' }</span> "
                f"<strong>{html.escape(o.name)}</strong><br>"
                f"<span class='detail'>{html.escape(o.detail)}</span>{fix}</div>"
            )
        meta = self.meta
        meta_html = (
            f"<p class='meta'>Duration: {meta.duration_s:.1f}s · "
            f"Resolution: {meta.width}×{meta.height} ({meta.aspect_label}) · "
            f"Audio: {'yes' if meta.has_audio else 'no'} · "
            f"Container: {html.escape(meta.container)} · "
            f"Size: {meta.size_mb} MB</p>"
            if meta and meta.width else ""
        )
        return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ClipCheck report — {html.escape(self.campaign)}</title>
<style>
body{{font-family:-apple-system,'Segoe UI',Roboto,sans-serif;max-width:760px;margin:0 auto;padding:24px;color:#222;background:#fafafa}}
.banner{{padding:18px;border-radius:10px;font-size:1.25rem;font-weight:700;margin:12px 0}}
.pass-banner{{background:#e6f9ec;border:2px solid #1a9e4b;color:#0f6b32}}
.fail-banner{{background:#fdeaea;border:2px solid #d33f3f;color:#8f1d1d}}
.check{{background:#fff;border:1px solid #ddd;border-left:6px solid #ccc;border-radius:8px;padding:12px;margin:10px 0}}
.check.pass{{border-left-color:#1a9e4b}} .check.fail{{border-left-color:#d33f3f}}
.badge{{display:inline-block;font-size:.75rem;font-weight:700;padding:2px 8px;border-radius:999px;color:#fff;margin-right:6px}}
.pass .badge{{background:#1a9e4b}} .fail .badge{{background:#d33f3f}}
.fix{{margin-top:8px;background:#fff7e6;border:1px dashed #d9a400;border-radius:6px;padding:8px;font-weight:600}}
.meta{{color:#555}} .foot{{color:#888;font-size:.85rem;margin-top:24px}}
</style></head><body>
<h1>ClipCheck report</h1>
<p>Campaign: <strong>{html.escape(self.campaign)}</strong> · Video: <code>{html.escape(self.video_path)}</code></p>
<div class="banner {banner[0]}">{banner[1]}</div>
{meta_html}
{''.join(rows)}
<div class="foot">Generated by ClipCheck v1.0.0 (local — your video never left this machine).</div>
</body></html>"""
