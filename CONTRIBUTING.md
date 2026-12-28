# Contributing — SorticAI Free IP Sentinel

Hygiene only. Not legal advice. Free edition only.

## Edition bumps

Bump the edition only for a functional change, an activation change, an eval change, or a hard-stop change.

Host-packaging splits, CI/hygiene/test-only updates, and doc alignments that leave root `SKILL.md` behavior, activation tiers, evals, and hard stops unchanged do not require an edition bump.

A content-only CLI or ecosystem observation tip must not bump the edition. Record a functional observation under the current CHANGELOG tip. Do not open a new edition heading for it, and do not restamp the public edition pins (SKILL.md, LICENSE, README, EXEC-SUMMARY, LAUNCH, `grok-bot-share/bot-template.json`, and the other stamps the hygiene check pins) for it.

A content-only daily host read goes in `docs/host-reads/ROLLING.md`. That file is outside every shipped pack and zip. Do not stack another same-edition daily read in CHANGELOG.md. The current edition may keep the single latest read block already recorded under the top heading.

Keep `docs/host-reads/ROLLING.md` at or under 40960 bytes. When a new read would pass that cap, rotate older dated entries verbatim into `docs/host-reads/archive/YYYY-MM.md`. Archive files stay outside every shipped pack and zip.

The CHANGELOG top edition heading is the current edition. A later commit may edit that tip. Do not rewrite git history to change an older heading.

## How notes land

Content notes and changelog notes go through a pull request. Squash-merge only. Do not push them directly to main.
