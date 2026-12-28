"""Unit tests: ffprobe wrapper and video rule checks."""
import pytest

from clipcheck.checks import video as v


def _meta(**kw):
    base = dict(duration_s=35.0, width=720, height=1280, has_audio=True,
                container="mp4", video_codec="h264", audio_codec="aac",
                size_bytes=5_000_000, size_mb=4.77)
    base.update(kw)
    return v.VideoMeta(**base)


RULES = {
    "duration": {"min": 30, "max": 120},
    "aspect_ratio": "9:16",
    "min_width": 720,
    "min_height": 1280,
    "max_size_mb": 200,
    "require_audio": True,
    "allowed_containers": ["mp4", "mov"],
}


def by_name(outcomes, name):
    return next(o for o in outcomes if o.name == name)


def test_all_pass_on_good_meta():
    outcomes = v.run_checks(_meta(), RULES)
    assert outcomes and all(o.passed for o in outcomes)


def test_duration_min_fail_has_fix():
    o = by_name(v.run_checks(_meta(duration_s=22.0), RULES), "duration_min")
    assert not o.passed and "22.0s" in o.detail and "30" in o.fix


def test_duration_max_fail():
    o = by_name(v.run_checks(_meta(duration_s=130.0), RULES), "duration_max")
    assert not o.passed and "130.0s" in o.detail and "120" in o.fix


def test_aspect_ratio_fail():
    o = by_name(v.run_checks(_meta(width=1280, height=720), RULES), "aspect_ratio")
    assert not o.passed and "16:9" in o.detail and "9:16" in o.fix


def test_min_resolution_fail():
    o = by_name(v.run_checks(_meta(width=480, height=854), RULES), "min_resolution")
    assert not o.passed and "480" in o.detail


def test_max_size_fail():
    o = by_name(v.run_checks(_meta(size_mb=250.5), RULES), "max_size")
    assert not o.passed and "250.5" in o.detail and "200" in o.fix


def test_require_audio_fail():
    o = by_name(v.run_checks(_meta(has_audio=False), RULES), "require_audio")
    assert not o.passed and "audio" in o.fix.lower()


def test_container_fail():
    o = by_name(v.run_checks(_meta(container="avi"), RULES), "container")
    assert not o.passed and "avi" in o.detail


def test_aspect_label_unknown_without_dims():
    assert v.VideoMeta(width=None, height=None).aspect_label == "unknown"


# --- real ffprobe runs against generated fixtures ---

def test_probe_good_fixture(fixtures):
    meta = v.probe(fixtures["good"])
    assert meta.width == 720 and meta.height == 1280
    assert meta.aspect_label == "9:16"
    assert meta.has_audio
    assert meta.container == "mp4"
    assert 34.0 <= (meta.duration_s or 0) <= 36.0


def test_probe_too_short_fails_min(fixtures):
    meta = v.probe(fixtures["too_short"])
    o = by_name(v.run_checks(meta, RULES), "duration_min")
    assert not o.passed


def test_probe_wrong_aspect_fails(fixtures):
    meta = v.probe(fixtures["wrong_aspect"])
    o = by_name(v.run_checks(meta, RULES), "aspect_ratio")
    assert not o.passed


def test_probe_no_audio_fails(fixtures):
    meta = v.probe(fixtures["no_audio"])
    assert not meta.has_audio
    o = by_name(v.run_checks(meta, RULES), "require_audio")
    assert not o.passed


def test_probe_corrupt_clean_error(fixtures):
    with pytest.raises(v.ProbeError) as exc:
        v.probe(fixtures["corrupt"])
    assert "Traceback" not in str(exc.value)


def test_probe_not_video_clean_error(fixtures):
    with pytest.raises(v.ProbeError):
        v.probe(fixtures["not_video"])


def test_probe_missing_file_clean_error():
    with pytest.raises(v.ProbeError) as exc:
        v.probe("/no/such/file.mp4")
    assert "not found" in str(exc.value).lower()


def test_probe_huge_nonvideo_clean_error(fixtures):
    with pytest.raises(v.ProbeError):
        v.probe(fixtures["huge"])


def test_missing_ffmpeg_hint(monkeypatch):
    monkeypatch.setattr(v.shutil, "which", lambda _b: None)
    with pytest.raises(v.DependencyError) as exc:
        v.require_ffmpeg()
    assert "apt install" in str(exc.value) and "brew install" in str(exc.value)


def test_malformed_aspect_ratio_fails_instead_of_crashing():
    # "9:0" used to raise ZeroDivisionError out of run_checks.
    for wanted in ["9:0", "0:16", "-9:16", "banana"]:
        o = by_name(v.run_checks(_meta(), {"aspect_ratio": wanted}), "aspect_ratio")
        assert not o.passed, wanted
