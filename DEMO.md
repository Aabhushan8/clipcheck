# ClipCheck — 3-Minute Demo Script

Use this to demo ClipCheck live (screen-share) or record a demo video.
Total: ~3 minutes. Props: the `samples/` folder.

## 0:00 — The pain (30s)

"Every clipper knows this: you spend an hour editing, you post, you wait three
days… and the campaign rejects your clip with no explanation. Zero payout.
Most rejections are dumb, avoidable rule breaks — wrong length, a missing
hashtag, a forgotten #ad. ClipCheck catches those in 30 seconds, before you post."

## 0:30 — Web app, failing clip (60s)

1. `bash clipcheck.sh serve` → open http://127.0.0.1:5000.
2. Campaign: **iheart-dontlietome**. Upload `samples/bad_clip.mp4`.
   Paste `samples/bad_caption.txt`. Click **Check my clip**.
3. Red FAIL banner. Scroll: "Clip is 20.0s — campaign needs at least 30s.
   FIX: Make your clip at least 30s long." / "Missing required hashtag #ad.
   FIX: Add the hashtag #ad to your caption."
4. "Every failure tells you exactly what to fix. No guessing."

## 1:30 — Web app, passing clip (30s)

1. Upload `samples/good_clip.mp4`, paste `samples/good_caption.txt`, check.
2. Green PASS banner, 16/16. "Post it with confidence."
3. Click **Download HTML** — "keep the report for your records."

## 2:00 — Command line (30s)

```bash
bash clipcheck.sh check --video samples/good_clip.mp4 \
  --caption-file samples/good_caption.txt --campaign iheart-dontlietome
# Result: PASS (16/16 checks passed), exit code 0
```

"Script it, batch-check a folder of clips, wire it into your workflow."

## 2:30 — Custom campaigns (30s)

"`list-campaigns` shows the four built-in profiles. `new-campaign` walks you
through adding your own — min duration, required hashtags, banned words — in
about two minutes. When a brand changes its brief, you update a text file, not
your memory."

## 3:00 — Close

"ClipCheck runs entirely on your machine — your video never leaves it. One-time
purchase, free 1.x updates, 14-day money-back guarantee. Stop donating free
content to rejected submissions."
