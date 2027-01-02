"""Unit tests: caption rule checks."""
from clipcheck.checks import caption as c


RULES = {
    "required_hashtags": ["#DontLieToMe", "#ad"],
    "required_phrases": ["Don't Lie To Me, an iHeart podcast"],
    "banned_phrases": ["buy views", "bot"],
    "min_length": 30,
    "max_length": 2200,
    "require_ad_disclosure": True,
}

GOOD = ("This dating story is WILD 😂 You won't believe what Lisa said! "
        "#DontLieToMe #ad Don't Lie To Me, an iHeart podcast — new episodes weekly!")


def by_name(outcomes, name):
    return next(o for o in outcomes if o.name == name)


def test_all_pass_good_caption():
    outcomes = c.run_checks(GOOD, RULES)
    assert outcomes and all(o.passed for o in outcomes)


def test_hashtag_case_insensitive():
    o = by_name(c.run_checks(GOOD.replace("#DontLieToMe", "#dontlietome"), RULES),
                "hashtag:#dontlietome")
    assert o.passed


def test_hashtag_missing_fix():
    o = by_name(c.run_checks("a plain caption with enough characters here #ad", RULES),
                "hashtag:#dontlietome")
    assert not o.passed and "Add the hashtag #dontlietome" in o.fix


def test_hashtag_boundary():
    # #adventures must not satisfy required #ad
    outcomes = c.run_checks("x" * 40 + " #adventures #DontLieToMe", RULES)
    assert not by_name(outcomes, "hashtag:#ad").passed


def test_required_phrase_missing():
    o = by_name(c.run_checks("long enough caption with #DontLieToMe and #ad hashtags here", RULES),
                "phrase:Don't Lie To Me, an iHeart podcast")
    assert not o.passed and "Include this exact phrase" in o.fix


def test_banned_phrase_fail():
    o = by_name(c.run_checks(GOOD + " buy views", RULES), "banned:buy views")
    assert not o.passed and "Remove the banned phrase" in o.fix


def test_banned_word_boundary_no_false_positive():
    # "robot" must not trip banned "bot"
    outcomes = c.run_checks(GOOD.replace("WILD", "robot"), RULES)
    assert by_name(outcomes, "banned:bot").passed


def test_banned_phrase_with_punctuation_edges():
    # A plain \b<phrase>\b never matches these: there is no word boundary
    # between a space and "#"/"$"/"@", or between "!"/"+" and a space,
    # so the banned phrase silently never fired.
    cases = [
        ("#giveaway", "join my #giveaway now everyone"),
        ("$100 free", "get $100 free today, no catch"),
        ("free!", "this is free! wow, click now"),
        ("c++", "learn c++ today in this clip"),
        ("@everyone", "hey @everyone look at this"),
        ("free money!", "free money! click the link"),
        ("#GiveAway", "join my #giveaway now everyone"),
    ]
    for banned, caption in cases:
        outcomes = c.run_checks(caption, {"banned_phrases": [banned]})
        assert not by_name(outcomes, f"banned:{banned}").passed, (banned, caption)


def test_banned_phrase_still_no_false_positives():
    # Guarding only word-character edges must keep these clean.
    cases = [
        ("bot", "a robot dances in this clip"),
        ("bot", "bots are not in this clip"),
        ("#giveaway", "my #giveaways roundup, part two"),
        ("free!", "unfree! is not a word I use"),
        ("$100 free", "get $100 freedom fries today"),
    ]
    for banned, caption in cases:
        outcomes = c.run_checks(caption, {"banned_phrases": [banned]})
        assert by_name(outcomes, f"banned:{banned}").passed, (banned, caption)


def test_banned_phrase_whitespace_variants():
    # Extra spaces, tabs, or a line break must not evade the check.
    for caption in ["buy views now", "buy  views now",
                    "buy\tviews now", "buy\nviews now"]:
        outcomes = c.run_checks(caption, {"banned_phrases": ["buy views"]})
        assert not by_name(outcomes, "banned:buy views").passed, caption


def test_banned_phrase_blank_never_fails_caption():
    # validate-profile rejects blank entries; a direct caller passing one
    # must not fail every caption.
    for banned in ["", "   "]:
        outcomes = c.run_checks("a perfectly fine caption",
                                {"banned_phrases": [banned]})
        assert by_name(outcomes, f"banned:{banned}").passed


def test_min_length_fail():
    o = by_name(c.run_checks("short #ad", RULES), "caption_min_length")
    assert not o.passed and "30" in o.fix


def test_max_length_fail():
    o = by_name(c.run_checks("x" * 2201, RULES), "caption_max_length")
    assert not o.passed and "2200" in o.fix


def test_ad_disclosure_variants():
    for variant in ["#ad", "#AD", "#sponsored", "paid partnership with iHeart"]:
        outcomes = c.run_checks("y" * 40 + " " + variant, {"require_ad_disclosure": True})
        assert by_name(outcomes, "ad_disclosure").passed, variant


def test_ad_disclosure_missing_fix():
    o = by_name(c.run_checks("y" * 40, {"require_ad_disclosure": True}), "ad_disclosure")
    assert not o.passed and "#ad" in o.fix


def test_ad_disclosure_more_variants():
    # Common platform labels that previously read as "no disclosure"
    for variant in ["sponsored by Acme", "Sponsored By Acme",
                    "paid promotion", "#paidpartnership", "paid ad",
                    "this is an advertisement", "promotion by Acme"]:
        outcomes = c.run_checks("y" * 40 + " " + variant, {"require_ad_disclosure": True})
        assert by_name(outcomes, "ad_disclosure").passed, variant


def test_ad_disclosure_no_substring_false_positives():
    # None of these disclose anything; each used to pass by substring match
    for caption in ["paid address in my bio, come say hi everyone",
                    "paid advice column, new post every single week",
                    "unpaid partnership with my friend, just for fun",
                    "self-promotion by me, nobody paid for this clip",
                    "self promotion by me, nobody paid for this clip",
                    "my #adventures in Kathmandu, part twelve today"]:
        outcomes = c.run_checks(caption, {"require_ad_disclosure": True})
        assert not by_name(outcomes, "ad_disclosure").passed, caption


def test_ad_disclosure_negated_phrase_does_not_pass():
    for caption in ["this is not an advertisement, I just love it",
                    "not sponsored by anyone, honest review as always",
                    "no paid partnership here, bought it with my money",
                    "this isn't a paid promotion, just my own opinion"]:
        outcomes = c.run_checks(caption, {"require_ad_disclosure": True})
        assert not by_name(outcomes, "ad_disclosure").passed, caption


def test_ad_disclosure_real_one_after_negated_mention():
    caption = "not sponsored by Acme, but this part is a paid partnership with Beta"
    outcomes = c.run_checks(caption, {"require_ad_disclosure": True})
    assert by_name(outcomes, "ad_disclosure").passed


def test_ad_disclosure_distant_negation_still_passes():
    # Only immediate negation counts; "not gonna lie" is not negating #ad
    outcomes = c.run_checks("not gonna lie this clip is wild #ad",
                            {"require_ad_disclosure": True})
    assert by_name(outcomes, "ad_disclosure").passed


def test_empty_caption():
    outcomes = c.run_checks("", RULES)
    fails = [o for o in outcomes if not o.passed]
    assert len(fails) >= 4  # length, hashtags, phrase, disclosure


def test_unicode_emoji_caption_no_crash():
    outcomes = c.run_checks("🎉" * 500 + " #ad #DontLieToMe", RULES)
    assert isinstance(outcomes, list)


def test_huge_caption_no_crash():
    outcomes = c.run_checks("x" * 1_000_000 + " #ad", RULES)
    assert not by_name(outcomes, "caption_max_length").passed


def test_empty_rules_pass_everything():
    assert c.run_checks("", {}) == []
