# ClipCheck — Frequently Asked Questions

**Does ClipCheck upload my video anywhere?**
No. Everything runs on your own computer. There is no account, no cloud, no
tracking. The web interface runs locally in your browser.

**Which campaigns does it support?**
Four rule profiles ship with it: `whop-generic`, `vyro-generic`,
`iheart-dontlietome` (a real campaign brief), and `clipster-generic`. You can add
any campaign in about two minutes with `new-campaign` or by editing a YAML file.

**Does a PASS guarantee my clip gets approved?**
No — and anyone who promises that is lying. Campaigns can reject clips for reasons
outside any rule list (reviewer discretion, budget exhaustion, duplicate detection).
ClipCheck eliminates the *avoidable* rejections: wrong length, missing hashtags,
missing #ad disclosure, banned words, wrong format. Those are the most common ones.

**Is this allowed by Whop / Vyro / Clipster?**
ClipCheck never touches your accounts on those platforms. It's a local file checker —
like spell-check for your clips. It doesn't post, bot, or automate anything on any
platform.

**What do I need installed?**
Python 3.9+ and ffmpeg (free). The installer checks both and tells you exactly what
to do if either is missing.

**Windows, Mac, or Linux?**
All three. Windows users run `clipcheck.bat`; Mac/Linux users run `clipcheck.sh`.

**Can I check many clips at once?**
Yes — the command line is built for it. Loop over a folder of clips in your
terminal, or run the web app repeatedly. Each check takes seconds.

**What if campaign rules change?**
Rule profiles are plain YAML files in `clipcheck/campaigns/`. Edit them in any text
editor and re-run `validate-profile` to confirm they're still valid.

**Do I get updates?**
Version 1.x rule-profile updates and bug fixes are included. Major new versions
(2.0+) may be paid upgrades — you'll always be notified first and never charged
without opting in.

**What's the refund policy?**
14 days, no questions asked. Email support with your order number.

**How do I get help?**
Email support (address in your purchase receipt). Include the campaign name, the
exact error message or a screenshot, and your OS — you'll get a fix or a workaround,
not a form letter.
