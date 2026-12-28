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


@pytest.mark.parametrize("profile,field", [
    # Well-typed but nonsense values used to pass validation, then
    # always-pass / always-fail / crash the check they configure.
    ({"name": "x", "video": {"aspect_ratio": "9:0"}}, "aspect_ratio"),
    ({"name": "x", "video": {"aspect_ratio": "banana"}}, "aspect_ratio"),
    ({"name": "x", "video": {"aspect_ratio": "-9:16"}}, "aspect_ratio"),
    ({"name": "x", "video": {"min_width": -720}}, "min_width"),
    ({"name": "x", "video": {"min_height": 0}}, "min_height"),
    ({"name": "x", "video": {"max_size_mb": -1}}, "max_size_mb"),
    ({"name": "x", "video": {"duration": {"min": -5}}}, "duration.min"),
    ({"name": "x", "video": {"duration": {"max": 0}}}, "duration.max"),
    ({"name": "x", "caption": {"min_length": -1}}, "min_length"),
    ({"name": "x", "caption": {"max_length": 0}}, "max_length"),
    ({"name": "  ", "video": {"min_width": 720}}, "name"),
    ({"name": "x", "video": {"allowed_containers": [".mp4"]}}, "allowed_containers"),
    ({"name": "x", "video": {"allowed_containers": [123]}}, "allowed_containers"),
    ({"name": "x", "caption": {"required_hashtags": ["#my tag"]}}, "required_hashtags"),
    ({"name": "x", "caption": {"required_hashtags": [""]}}, "required_hashtags"),
    ({"name": "x", "caption": {"banned_phrases": [""]}}, "banned_phrases"),
    ({"name": "x", "caption": {"required_phrases": [None]}}, "required_phrases"),
])
def test_nonsense_values_explained(profile, field):
    errors = cp.validate_profile_data(profile)
    assert any(field in e for e in errors), errors


def test_bool_is_not_a_number():
    # YAML `min_width: true` — bool subclasses int, must not pass as 1px.
    errors = cp.validate_profile_data({"name": "x", "video": {"min_width": True}})
    assert any("min_width" in e and "bool" in e for e in errors)
    errors = cp.validate_profile_data(
        {"name": "x", "video": {"duration": {"min": True}}})
    assert any("duration.min" in e for e in errors)


def test_non_finite_number_explained():
    errors = cp.validate_profile_data(
        {"name": "x", "video": {"max_size_mb": float("inf")}})
    assert any("max_size_mb" in e and "finite" in e for e in errors)


def test_edge_values_still_valid():
    # Zero minimums and a hashtag written without '#' are legitimate.
    profile = {"name": "x",
               "video": {"duration": {"min": 0, "max": 90},
                         "aspect_ratio": "1:1", "allowed_containers": ["mp4"]},
               "caption": {"min_length": 0, "required_hashtags": ["ad"]}}
    assert cp.validate_profile_data(profile) == []
