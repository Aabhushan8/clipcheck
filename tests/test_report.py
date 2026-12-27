"""Unit tests: report model and HTML/JSON/text export."""
import json

from clipcheck.checks.report import CheckReport
from clipcheck.checks.video import CheckOutcome, VideoMeta


def _report(passed: bool) -> CheckReport:
    rep = CheckReport(campaign="vyro-generic", video_path="clip.mp4", caption="hello #ad")
    rep.meta = VideoMeta(duration_s=35.0, width=720, height=1280, has_audio=True,
                         container="mp4", size_mb=4.5)
    rep.add(CheckOutcome("duration_min", True, "ok"))
    if passed:
        rep.add(CheckOutcome("hashtag:#ad", True, "found"))
    else:
        rep.add(CheckOutcome("hashtag:#ad", False, "missing", "Add #ad to your caption."))
    return rep


def test_aggregation():
    assert _report(True).passed
    rep = _report(False)
    assert not rep.passed
    assert len(rep.failures) == 1
    assert rep.fixes == ["Add #ad to your caption."]


def test_json_roundtrip():
    data = json.loads(_report(False).to_json())
    assert data["passed"] is False
    assert data["campaign"] == "vyro-generic"
    assert data["summary"] == {"total": 2, "passed": 1, "failed": 1}
    assert data["video_meta"]["resolution"] == "720x1280"
    assert any(c["fix"] == "Add #ad to your caption." for c in data["checks"])


def test_text_contains_fixes():
    text = _report(False).to_text()
    assert "FAIL" in text and "FIX: Add #ad to your caption." in text


def test_html_escapes_and_banners():
    rep = _report(False)
    rep.caption = "<script>alert(1)</script>"
    html_out = rep.to_html()
    assert "FAIL — fix the items below" in html_out
    assert "Add #ad to your caption." in html_out
    pass_html = _report(True).to_html()
    assert "PASS — ready to post" in pass_html


def test_html_escapes_check_details():
    rep = CheckReport(campaign="<b>evil</b>", video_path="x.mp4")
    rep.add(CheckOutcome("<img>", False, "<script>", "<b>fix</b>"))
    html_out = rep.to_html()
    assert "<script>" not in html_out and "&lt;script&gt;" in html_out
    assert "<b>evil</b>" not in html_out
