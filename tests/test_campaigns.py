"""Unit tests: campaign profile loading and validation."""
import os

import pytest
import yaml

from clipcheck import campaigns as cp


def test_all_shipped_profiles_valid():
    for fname in os.listdir(cp.CAMPAIGN_DIR):
        if fname.endswith(".yaml"):
            assert cp.validate_profile_file(os.path.join(cp.CAMPAIGN_DIR, fname)) == [], fname


def test_expected_campaigns_listed():
    names = {c.name for c in cp.list_campaigns()}
    assert {"whop-generic", "vyro-generic", "iheart-dontlietome", "clipster-generic"} <= names


def test_load_iheart_rules():
    camp = cp.load_campaign("iheart-dontlietome")
    assert camp.video["duration"]["min"] == 30
    assert "#DontLieToMe" in camp.caption["required_hashtags"]
    assert "Don't Lie To Me, an iHeart podcast" in camp.caption["required_phrases"]
    assert camp.caption["require_ad_disclosure"] is True


def test_unknown_campaign_clean_error():
    with pytest.raises(cp.ProfileError) as exc:
        cp.load_campaign("no-such-campaign")
    assert "Unknown campaign" in str(exc.value)


def test_malformed_yaml_explained(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("name: [unclosed\n", encoding="utf-8")
    errors = cp.validate_profile_file(str(p))
    assert errors and "Invalid YAML" in errors[0]


def test_empty_yaml_explained(tmp_path):
    p = tmp_path / "empty.yaml"
    p.write_text("", encoding="utf-8")
    assert any("empty" in e.lower() for e in cp.validate_profile_file(str(p)))


def test_missing_name_explained(tmp_path):
    p = tmp_path / "noname.yaml"
    p.write_text(yaml.safe_dump({"video": {"duration": {"min": 30}}}), encoding="utf-8")
    errors = cp.validate_profile_file(str(p))
    assert any("name" in e for e in errors)


def test_unknown_key_explained():
    errors = cp.validate_profile_data({"name": "x", "video": {"frobnicate": 1}})
    assert any("frobnicate" in e for e in errors)


def test_wrong_type_explained():
    errors = cp.validate_profile_data({"name": "x", "video": {"min_width": "wide"}})
    assert any("min_width" in e and "int" in e for e in errors)


def test_min_gt_max_explained():
    errors = cp.validate_profile_data(
        {"name": "x", "video": {"duration": {"min": 90, "max": 30}}})
    assert any("must not be greater" in e for e in errors)


def test_no_rules_explained():
    assert any("check nothing" in e for e in cp.validate_profile_data({"name": "x"}))


def test_not_a_mapping_explained():
    errors = cp.validate_profile_data(["just", "a", "list"])
    assert errors and "mapping" in errors[0].lower()


def test_missing_file_explained():
    errors = cp.validate_profile_file("/no/such/profile.yaml")
    assert errors and "not found" in errors[0].lower()


def test_validate_binary_profile_file_no_traceback(tmp_path):
    """QA regression: a non-UTF8 profile must validate as INVALID, not crash."""
    p = tmp_path / "binary.yaml"
    p.write_bytes(bytes(range(256)) * 64)
    errors = cp.validate_profile_file(str(p))
    assert errors and any("UTF-8" in e for e in errors)
