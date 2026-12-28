# LAUNCH: SorticAI Free IP Sentinel v0.5.83-free

**Status**: Public on GitHub. v0.5.83-free patched 2026-12-01 (OpenAI first: GitHub Latest this read is still **0.172.0** dated 24 Nov, not a prerelease. No row is dated 30 Nov. The first row is still a prerelease published 27 Nov and is not the Latest badge. A 30 Nov fetch of that prerelease is not a 30 Nov stable CLI. A higher alpha number is not Latest. The 29 Nov sentence that no row is dated 29 Nov is still this page. Do not copy the alpha tag. Do not shrink the body. Least privilege stays. Do not copy a token. Anthropic second: raw CHANGELOG.md still leads with **2.1.332** and has no date. There is still no **2.1.324**. No release dated 30 Nov. Do not invent a date on the raw heading. A date inside an older heading that has now arrived is not a new binary and not leave to publish. Do not copy a model name from that older heading. Do not copy the bullets. A scheduled or headless run is not proof a human was watching. Grok Build third: this curl returned **403**. The feed curl returned **403**. Do not replace the recorded line **v1.0.92** dated 19 Nov. Two 403s are not agreement. The 29 Nov sentence that the curl was **200** is that day's read. The headless feature URL stays **404**. A status-page 403 is not a timestamp. A page render is not this curl. Do not copy a third-party later number. A passing test with a failing gate is not a merge. Do not lower the gate. Marketplace Hold).

Repo: https://github.com/Reghnam/sortic-ip-sentinel-free

Shareable one-pager: [EXEC-SUMMARY.md](EXEC-SUMMARY.md). Lunch try sheet: [HITL-LUNCH.md](HITL-LUNCH.md).

## 1. OpenAI (primary distribution)

**Codex CLI / IDE**
```bash
git clone https://github.com/Reghnam/sortic-ip-sentinel-free.git
cp -r sortic-ip-sentinel-free/chatgpt-skill ~/.agents/skills/sortic-ip-sentinel-free
# fallback path still used by some Codex builds:
# cp -r sortic-ip-sentinel-free/chatgpt-skill ~/.codex/skills/sortic-ip-sentinel-free
```
Project-local: copy to `.agents/skills/sortic-ip-sentinel-free`. Invoke with `$` or `/skills`. Implicit match uses the description.

**ChatGPT Skills (Business / Enterprise / Edu)**
1. Download ZIP of `chatgpt-skill/` (or clone and zip that folder so `SKILL.md` is at the zip root).
2. Skills tab → upload. Invoke with `@`. Zip is scanned — no secrets.

**Custom GPT (fallback, hosted sharing)**
See `openai-gpt-package/HOW_TO_CREATE_IN_OPENAI.md`.

## 2. Anthropic Claude Code

```bash
git clone https://github.com/Reghnam/sortic-ip-sentinel-free.git
cp -r sortic-ip-sentinel-free/claude-code-skill ~/.claude/skills/sortic-ip-sentinel-free
```

Project-local: `.claude/skills/sortic-ip-sentinel-free/`. `references/` is already inside that folder.

**Claude.ai / Cowork:** use the Claude archive from `scripts/build-packs.py`. The skill folder is the top of that archive, and the folder name matches `name`. Do not put `SKILL.md` at the archive root. See the README Claude section. Local `~/.claude/skills/` still does not auto-sync. Enablement / `CLAUDE_CODE_SYNC_SKILLS=1` is a publish. Skills enabled on a claude.ai account sync into Claude Code terminal sessions (v2.1.273+) from the claude.ai upload pack. Local `~/.claude/skills/` still does not auto-upload. The owner's live claude.ai upload/activation test is **UNVERIFIED / pending owner run**.

## 3. Grok / Grok Build

```bash
git clone https://github.com/Reghnam/sortic-ip-sentinel-free.git
cp -r sortic-ip-sentinel-free/grok-skill ~/.grok/skills/sortic-ip-sentinel-free
```

Grok Build / project: `.grok/skills/sortic-ip-sentinel-free/` (does **not** scan project `.agents/skills/`; user-level `~/.agents/skills/` **is** discovered). Headless (`grok -p`) uses numbered options + optional JSON. Do not ask the Grok viewer to run shell commands. **This `cp` is Grok Build / CLI — not Grok Bot.**

**Grok Bot:** Save / Plugins → enable `sortic-ip-sentinel-free` **per Bot**. Do not `cp` to `~/.grok/skills/`. Do not use Teach-by-demonstration as the install path (publish). Bot must not email third parties unless this turn names them. Backup is not publish.

**Share pack (prepare only):** `grok-bot-share/` export = profile/skills/routines config only (`bot-template.json`) — no secrets, no corpus paths, no API keys. **Do not publish live overnight.** Live marketplace publish stays **L3 for the owner (L3)**. Never park the private US corpus (PRIVATE) on the Bot disk.

## 4. Cursor

**Cloud Agents — project `.cursor/skills/`:**

```bash
mkdir -p .cursor/skills/sortic-ip-sentinel-free
cp -r cursor-skill/. .cursor/skills/sortic-ip-sentinel-free/
```

Zip: `free-ip-sentinel-cursor-v0.5.83-free.zip` from `cursor-skill/`. See `.cursor/skills/README.md`.

**Custom Modes = pin skill.** Pin `sortic-ip-sentinel-free` on the lunch Custom Mode.

**User-global:** `cp -r cursor-skill ~/.cursor/skills/sortic-ip-sentinel-free`

**Sync Skills** copies `~/.cursor/skills/` only — not `~/.agents/skills/`. Treat Sync as a publish; lunch default off.

**Scan before ship.** Third-party marketplace skills are untrusted — inspect before attach; do not bundle them into the lunch zip. SDK `skills=all` is a hop. Marketplace publish still Hold.

Root `SKILL.md` + `references/` is the agentskills.io canonical pack (same behaviour, rich frontmatter).

## 5. Verification Checklist

- [ ] L3 triggers ("protect the IP", "run IP-sensitive moment", "Bot will email the deck — protect the IP")
- [ ] L0 silence on privacy/config/meta work, US IP corpus ticks, workspace renewal, weekly backup, livestream attend
- [ ] Headless: stamp → numbered 1–8 → JSON schema `sorticai.hygiene_package.v1` (includes `agent_exposure`, `owner_gated`)
- [ ] Unnamed headless default-delivers 1+8 same turn
- [ ] Disclaimers appear on all outputs
- [ ] All deliverables are free-only (no paid language)
- [ ] Evals in `references/evals.md` still pass (now 127: universal-directory / hooks-web-install / claude-name-cache / galaxy-finale 124–127; origin 90–123 kept)
- [ ] Unnamed GitHub auto-push / registrar login / partner send / pay / identity / voice provision / yolo-send → decline
- [ ] Backup ≠ publish; truncated/junk/placeholder files are not originals; image-only ≠ numbered facts
- [ ] Bot share / marketplace clone is a demo channel; callable hops hold internals
- [ ] API no-train is not treated as ChatGPT no-train; Skills execution is not treated as ZDR-covered
- [ ] Bot screens are not treated as isolation; Bot-to-Bot DM is a hop
- [ ] Astra define-completion: do not stop after the L3 stamp; do not pad extra refuse language
- [ ] App Builder live preview is a demo; unnamed Vercel deploy is declined
- [ ] claude.ai enablement / CLAUDE_CODE_SYNC_SKILLS=1 is a publish; local ~/.claude/skills/ still does not auto-sync
- [ ] disallowed-tools / skill-scan / US-host are not vaults; sign-out is not a wipe; invention screenshots still CSAM-scanned
- [ ] Private-corpus RAG is sidecar/offline; unknown sidecar → offline fixtures; ingest / bundle / Bot disk declined; ticks stay L0
- [ ] Cursor Cloud Agents use `cursor-skill/` → project `.cursor/skills/` or Sync of `~/.cursor/skills/` only (not `~/.agents/skills/`)
- [ ] Lunch HITL eight prompts plus F1–F4 and T1–T5 in HITL-LUNCH.md pass on each claimed stack; do not conflate Friedberg hosts clip / Satya Summit / Satya blog
- [ ] Grok Bot install is Save / Plugins enable-per-Bot — not `cp ~/.grok/skills/` (Build)
- [ ] Grok Bot share pack (`grok-bot-share/`) is config only; do not publish live overnight
- [ ] Scan before ship: third-party marketplace skills untrusted; inspect-before-attach

**This is free procedural hygiene only. Not legal advice. No guarantees.**
