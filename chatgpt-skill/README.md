# SorticAI Free IP Sentinel — ChatGPT / Codex (v0.5.83-free)

OpenAI-first package. Minimal SKILL.md frontmatter (`name` + `description` + license/metadata). Display and invocation live in `agents/openai.yaml`.

Canonical rich source: https://github.com/Reghnam/sortic-ip-sentinel-free

## Install

**Codex CLI / IDE (preferred path, 2026 docs)**
```bash
git clone https://github.com/Reghnam/sortic-ip-sentinel-free.git
cp -r sortic-ip-sentinel-free/chatgpt-skill ~/.agents/skills/sortic-ip-sentinel-free
```
Also scanned: project `.agents/skills/`, `~/.codex/skills/`, `/etc/codex/skills`. Cursor Cloud Agents: project `.cursor/skills/`. Sync Skills = `~/.cursor/skills/` only. Custom Modes = pin skill. Scan before ship — marketplace skills untrusted.

Invoke: `$sortic-ip-sentinel-free` or `/skills`. Implicit match uses the description (front-loaded triggers, 1024 chars). Headless `-p`: unnamed L3 **default-delivers 1 (show/hold) + 8 (JSON)**; or add "Output numbered options and hygiene package JSON."

Starting in **Codex CLI 0.176.0+**, the default initial skill list omits skill descriptions (only names and locations are shown), which breaks implicit description-based discovery unless the user invokes explicitly (`$sortic-ip-sentinel-free` or `/skills`) or enables descriptions.

Optional `[features]` setting in `~/.codex/config.toml`:

```toml
[features]
omit_skill_descriptions = false
```

Restart Codex CLI after that change.

**ChatGPT Skills (Business / Enterprise / Edu)**
Zip **this folder** so `SKILL.md` is at the zip root. Skills tab → upload. Invoke with `@`.

## Why this variant
- OpenAI hosts may reject extra frontmatter keys (`when-to-use`, `user-invocable`, `compatibility`).
- Descriptions can be truncated in the Codex skills list — triggers are in the first sentence.
- `allow_implicit_invocation: true` so L2/L3 language can auto-load the skill.
- No MCP tool dependencies. Core hygiene is self-contained. Prefer instructions over scripts.
- Computer-use / Bot email-push-post / callable hop is a demo channel (catalog item 5 + `agent_exposure` JSON). Never email leftover drafts, partner pre-reads, or fit-notes unless this turn names recipient AND action. Backup is not publish. `--yolo` is not owner approval. Voice/phone provision is declined. Skill zip is scanned — no secrets; scan again after change before plugin submit. MCP Scan Tools is a snapshot (not a live fetch). Plugin-bundled hooks stay skipped until trusted; this skill has none. De-identified / ZDR is not a vault. API no-train ≠ ChatGPT no-train. Skills/Agents/Files/Conversations/chatkit/batches/videos/fine-tuning are ZDR-ineligible. CSAM scan of image/file inputs overrides ZDR/MAM/Eyes Off. Image gen ZDR-yes / Eyes Off no. None-retention videos project ≠ lane. Local-computer execution is not a vault. `default_version` / omit-version / `latest` are live pointers — pin an integer. Shared Bot sessions are account-wide. Screens ≠ security boundary. Bot-to-Bot DM is a hop. Marketplace job-taking is access grant + send. Reviewer hop / mailbox / Grok-share / access grant / drafts≠send / voice screen-share / Sites=production / user-override apply. Done requires path+link.
- Builder worksheet: not legal advice; do not send outputs as legal analysis.

**Not legal advice. No guarantees. Free only.**
