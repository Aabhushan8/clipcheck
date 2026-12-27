"""E2E tests: Flask web UI via the test client."""
import io
import json
import os

import pytest

from clipcheck.app import create_app


@pytest.fixture()
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def _post_video(client, video_path, caption, campaign="iheart-dontlietome"):
    with open(video_path, "rb") as fh:
        data = {
            "campaign": campaign,
            "caption": caption,
            "video": (io.BytesIO(fh.read()), os.path.basename(video_path)),
        }
    return client.post("/check", data=data, content_type="multipart/form-data")


def test_index_loads_with_campaigns(client):
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    for name in ("whop-generic", "vyro-generic", "iheart-dontlietome", "clipster-generic"):
        assert name in html
    assert "Check my clip" in html


def test_web_good_clip_passes(client, fixtures):
    resp = _post_video(client, fixtures["good"],
                       "This dating story is WILD! #DontLieToMe #ad "
                       "Don't Lie To Me, an iHeart podcast — new episodes weekly!")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "PASS — looks ready to post" in html


def test_web_bad_clip_fails_with_fix_text(client, fixtures):
    resp = _post_video(client, fixtures["too_short"], "funny clip lol buy views")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "FAIL — fix the items below" in html
    assert "Make your clip at least 30s long" in html
    assert "Add the hashtag #ad to your caption" in html
    assert "Download HTML report" in html and "Download JSON report" in html


def test_web_missing_video_400(client):
    resp = client.post("/check", data={"campaign": "vyro-generic", "caption": "x"},
                       content_type="multipart/form-data")
    assert resp.status_code == 400
    assert "choose a video file" in resp.get_data(as_text=True)


def test_web_corrupt_video_400_no_traceback(client, fixtures):
    resp = _post_video(client, fixtures["corrupt"], "caption #ad")
    assert resp.status_code == 400
    body = resp.get_data(as_text=True)
    assert "Traceback" not in body


def test_web_unknown_campaign_400(client, fixtures):
    resp = _post_video(client, fixtures["good"], "x", campaign="nope")
    assert resp.status_code == 400
    assert "Unknown campaign" in resp.get_data(as_text=True)


def test_web_download_json(client, fixtures):
    resp = _post_video(client, fixtures["too_short"], "funny clip lol buy views")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Download HTML report" in html
    # Round-trip a minimal report payload through the download endpoint directly
    payload = json.dumps({
        "campaign": "iheart-dontlietome", "video": "x.mp4", "caption_length": 5,
        "checks": [{"name": "duration_min", "passed": False,
                    "detail": "too short", "fix": "make it longer"}],
    })
    dl = client.post("/download/json", data={"report_json": payload})
    assert dl.status_code == 200
    assert json.loads(dl.get_data(as_text=True))["passed"] is False


def test_web_download_html(client):
    payload = json.dumps({
        "campaign": "vyro-generic", "video": "x.mp4", "caption_length": 5,
        "checks": [{"name": "duration_min", "passed": True, "detail": "ok", "fix": ""}],
    })
    dl = client.post("/download/html", data={"report_json": payload})
    assert dl.status_code == 200
    assert "ClipCheck report" in dl.get_data(as_text=True)


# ---- QA regression tests (hostile inputs) ----

def _extract_report_json(page_html):
    """Pull the hidden report_json value exactly as the rendered page ships it."""
    import html as _html
    import re as _re
    m = _re.search(r"name=\"report_json\" value='(.*?)'>", page_html, _re.S)
    assert m, "report page must carry a report_json payload"
    return _html.unescape(m.group(1))


def test_web_download_roundtrip_from_rendered_page(client, fixtures):
    """QA regression: the page's own Download buttons must work (was HTTP 500:
    report_json was double-encoded by the template)."""
    resp = _post_video(client, fixtures["too_short"], "funny clip lol buy views")
    assert resp.status_code == 200
    payload = _extract_report_json(resp.get_data(as_text=True))
    for fmt in ("html", "json"):
        dl = client.post(f"/download/{fmt}", data={"report_json": payload})
        assert dl.status_code == 200, fmt
    assert "ClipCheck report" in client.post(
        "/download/html", data={"report_json": payload}).get_data(as_text=True)
    data = json.loads(client.post(
        "/download/json", data={"report_json": payload}).get_data(as_text=True))
    assert data["passed"] is False and data["campaign"] == "iheart-dontlietome"


def test_web_download_double_encoded_payload_tolerated(client):
    """QA regression: double-encoded payloads (older pages) must not 500."""
    inner = json.dumps({"campaign": "vyro-generic", "video": "x.mp4",
                        "caption_length": 5, "checks": []})
    dl = client.post("/download/json", data={"report_json": json.dumps(inner)})
    assert dl.status_code == 200


def test_web_download_garbage_payload_400_no_traceback(client):
    for bad in ("not-json{{{", "[1,2,3]", "42"):
        dl = client.post("/download/json", data={"report_json": bad})
        assert dl.status_code == 400, bad
        assert "Traceback" not in dl.get_data(as_text=True)


def test_web_download_huge_caption_length_clamped(client):
    """QA regression: a hostile caption_length must not cause a memory blowup."""
    payload = json.dumps({"campaign": "vyro-generic", "video": "x.mp4",
                          "caption_length": 10 ** 12, "checks": []})
    dl = client.post("/download/json", data={"report_json": payload})
    assert dl.status_code == 200


def test_web_oversized_caption_gets_fail_report_not_413(client, fixtures):
    """QA regression: a 1M-char caption must get a campaign-rule FAIL (200),
    not a confusing 413 'file too large'."""
    resp = _post_video(client, fixtures["good"], "x" * 1_000_000)
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "FAIL" in body and "caption_max_length" in body


def test_web_xss_caption_escaped_in_report(client, fixtures):
    """QA regression: HTML/JS in the caption must not execute in the report page."""
    resp = _post_video(client, fixtures["good"],
                       "<script>alert(1)</script><img src=x onerror=alert(2)> #ad")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "<script>alert" not in body
    assert "<img src=x" not in body


def test_web_no_temp_residue_after_uploads(client, fixtures, tmp_path):
    """QA regression: temp upload files must be deleted after every check."""
    import glob
    import tempfile
    before = set(glob.glob(os.path.join(tempfile.gettempdir(), "tmp*")))
    _post_video(client, fixtures["corrupt"], "caption #ad")
    _post_video(client, fixtures["good"], "ok caption #ad " * 5)
    after = set(glob.glob(os.path.join(tempfile.gettempdir(), "tmp*")))
    assert after - before == set()


def test_web_download_leaves_no_temp_files(client):
    """QA regression: downloads must stream from memory, not leave /tmp files."""
    import glob
    import tempfile
    payload = json.dumps({"campaign": "vyro-generic", "video": "x.mp4",
                          "caption_length": 5, "checks": []})
    before = set(glob.glob(os.path.join(tempfile.gettempdir(), "clipcheck-report.*")))
    client.post("/download/html", data={"report_json": payload})
    client.post("/download/json", data={"report_json": payload})
    after = set(glob.glob(os.path.join(tempfile.gettempdir(), "clipcheck-report.*")))
    assert after - before == set()
