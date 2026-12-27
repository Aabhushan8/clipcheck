"""E2E tests: CLI commands via the real entry point (no tracebacks on user errors)."""
import io
import json
import os
import subprocess
import sys

import pytest

from clipcheck.cli import main

PRODUCT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SAMPLES = os.path.join(PRODUCT, "samples")


def run_cli(argv):
    """Run main(), capturing stdout/stderr. Returns (exit_code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        code = main(argv)
    finally:
        sys.stdout, sys.stderr = old_out, old_err
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def good_caption_file(tmp_path_factory):
    p = tmp_path_factory.mktemp("caps") / "good.txt"
    p.write_text(
        "This dating story is WILD! #DontLieToMe #ad "
        "Don't Lie To Me, an iHeart podcast — new episodes weekly!", encoding="utf-8")
    return str(p)


def test_cli_check_good_passes(fixtures, good_caption_file):
    code, out, err = run_cli(["check", "--video", fixtures["good"],
                              "--caption-file", good_caption_file,
                              "--campaign", "iheart-dontlietome"])
    assert code == 0, out + err
    assert "PASS" in out and "16/16" in out


def test_cli_check_bad_fails_with_named_failures(fixtures):
    code, out, err = run_cli(["check", "--video", fixtures["too_short"],
                              "--caption", "funny clip lol buy views",
                              "--campaign", "iheart-dontlietome"])
    assert code == 1
    assert "FAIL" in out
    for needle in ["duration_min", "hashtag:#ad", "hashtag:#dontlietome", "banned:buy views",
                   "ad_disclosure", "FIX:"]:
        assert needle in out, needle


def test_cli_check_json_format(fixtures, good_caption_file):
    code, out, _ = run_cli(["check", "--video", fixtures["good"],
                            "--caption-file", good_caption_file,
                            "--campaign", "iheart-dontlietome", "--format", "json"])
    assert code == 0
    assert json.loads(out)["passed"] is True


def test_cli_check_html_out_file(fixtures, good_caption_file, tmp_path):
    report = str(tmp_path / "r.html")
    code, out, _ = run_cli(["check", "--video", fixtures["good"],
                            "--caption-file", good_caption_file,
                            "--campaign", "iheart-dontlietome",
                            "--format", "html", "--out", report])
    assert code == 0 and os.path.isfile(report)
    assert "ClipCheck report" in open(report, encoding="utf-8").read()


def test_cli_missing_video_clean_error():
    code, out, err = run_cli(["check", "--video", "/no/such.mp4",
                              "--caption", "x", "--campaign", "vyro-generic"])
    assert code == 2
    assert "Error:" in err and "Traceback" not in err


def test_cli_corrupt_video_clean_error(fixtures):
    code, out, err = run_cli(["check", "--video", fixtures["corrupt"],
                              "--caption", "x", "--campaign", "vyro-generic"])
    assert code == 2
    assert "Error:" in err and "Traceback" not in err


def test_cli_unknown_campaign_clean_error(fixtures):
    code, out, err = run_cli(["check", "--video", fixtures["good"],
                              "--caption", "x", "--campaign", "nope"])
    assert code == 2
    assert "Unknown campaign" in err and "Traceback" not in err


def test_cli_list_campaigns():
    code, out, _ = run_cli(["list-campaigns"])
    assert code == 0
    for name in ("whop-generic", "vyro-generic", "iheart-dontlietome", "clipster-generic"):
        assert name in out


def test_cli_validate_profile_good_and_bad(tmp_path):
    good = os.path.join(PRODUCT, "clipcheck", "campaigns", "vyro-generic.yaml")
    assert run_cli(["validate-profile", good])[0] == 0
    bad = tmp_path / "bad.yaml"
    bad.write_text("video:\n  duration:\n    min: 90\n    max: 30\n", encoding="utf-8")
    code, out, _ = run_cli(["validate-profile", str(bad)])
    assert code == 1 and "INVALID" in out and "greater" in out


def test_cli_new_campaign(tmp_path):
    out_path = str(tmp_path / "brand-x.yaml")
    code, out, _ = run_cli(["new-campaign", "brand-x", "--out", out_path])
    assert code == 0 and os.path.isfile(out_path)
    assert run_cli(["validate-profile", out_path])[0] == 0


def test_cli_new_campaign_bad_name():
    code, out, err = run_cli(["new-campaign", "bad name!"])
    assert code == 2 and "Error:" in err


def test_cli_version():
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0


def test_cli_binary_caption_file_clean_error(fixtures, tmp_path):
    """QA regression: a non-UTF8 caption file must not print a traceback."""
    p = tmp_path / "binary.txt"
    p.write_bytes(bytes(range(256)) * 64)
    code, out, err = run_cli(["check", "--video", fixtures["good"],
                              "--caption-file", str(p),
                              "--campaign", "whop-generic"])
    assert code == 2
    assert "Traceback" not in err
    assert "Error:" in err and "UTF-8" in err


def test_cli_missing_caption_file_clean_error(fixtures):
    code, out, err = run_cli(["check", "--video", fixtures["good"],
                              "--caption-file", "/no/such/caption.txt",
                              "--campaign", "whop-generic"])
    assert code == 2
    assert "Traceback" not in err and "Error:" in err


def test_cli_oversized_caption_fails_fast(fixtures):
    """QA regression: 1M-char caption must FAIL quickly, not hang or crash."""
    import time
    start = time.monotonic()
    code, out, err = run_cli(["check", "--video", fixtures["good"],
                              "--caption", "x" * 1_000_000,
                              "--campaign", "whop-generic"])
    elapsed = time.monotonic() - start
    assert code == 1
    assert "caption_max_length" in out
    assert elapsed < 10, f"took {elapsed:.1f}s"
