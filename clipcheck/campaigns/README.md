# Campaign profile schema

A campaign profile is a YAML file. `python -m clipcheck validate-profile FILE.yaml`
checks it and explains every error.

```yaml
name: my-campaign                 # required, string
description: What this campaign is about.   # optional

video:                            # optional, at least one of video/caption required
  duration:
    min: 30                       # seconds, number
    max: 120                      # seconds, number
  aspect_ratio: "9:16"            # e.g. "9:16", "16:9", "1:1"
  min_width: 720                  # pixels, integer
  min_height: 1280                # pixels, integer
  max_size_mb: 200                # number
  require_audio: true             # boolean
  allowed_containers: [mp4, mov]  # list of container names (lowercase)

caption:                          # optional
  required_hashtags: ["#ad", "#MyTag"]   # matched case-insensitively
  required_phrases: ["exact phrase"]    # must appear (case-insensitive)
  banned_phrases: ["buy views"]         # must NOT appear
  min_length: 20                  # characters, integer
  max_length: 2200                # characters, integer
  require_ad_disclosure: true     # boolean — #ad, #sponsored, "paid partnership", etc.
```

Validation also rejects values that are the right type but cannot work:
negative or zero limits (`min_width: -720`, `max_length: 0`), a boolean where
a number belongs (`min_width: true`), an aspect ratio that is not two
positive whole numbers (`"9:0"`), empty entries in the phrase/hashtag/
container lists, a hashtag with spaces (`"#my tag"`), and a container written
with a dot (`".mp4"` instead of `"mp4"`). Each error names the field and the
fix, so a typo is caught by `validate-profile` instead of silently making a
check always pass or always fail.

Generate a starter file with: `python3 -m clipcheck new-campaign my-campaign`
