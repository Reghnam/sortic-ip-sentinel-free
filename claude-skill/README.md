# SorticAI Free IP Sentinel — Claude (v0.5.83-free)

Anthropic-strict package. SKILL.md YAML is **only** `name` + `description` (required). Name is kebab-case, ≤64 chars. Description says what the skill does and when to use it. Headless, Bot-to-Bot, and computer-use count only when they will show, email, push, post, or pass the work. Generic privacy, telemetry, and debug stay out. No XML.

`references/` is **bundled**. One copy is a complete skill. Evals: `references/evals.md` (281; ≥3 required). Dist-path extra keys error on claude.ai/API. Skill-scan is not a vault. Sign-out ≠ wipe synced skills. Degrees of freedom: low on send/publish/pay/login/access-grant/hooks/CI-apply. Pin `latest` is a live production channel. `allowed-tools` / `disallowed-tools` are one-turn then clear — this skill adds neither. Custom claude.ai Skills are per-user and do not auto-sync; settings enablement may sync to Cowork — neither is a vault. **Skills are not covered by ZDR** (definitions and execution retained). Authors ≠ own reviewers. No scripts. One focused skill. A skill is an instruction package. This free skill stays instructions-only.

Paste-in nudge and the install check: [SETUP.md](SETUP.md).

## Distribution paths

**claude.ai, Claude Desktop, and the Skills API.** Use this `claude-skill/` pack. Upload `sortic-ip-sentinel-free.zip` from `python3 scripts/build-packs.py`. The zip nests files under `sortic-ip-sentinel-free/`. Frontmatter stays within the six Agent Skills spec fields and this pack keeps `name` and `description` only. `description` is at most 1,024 characters, with trigger terms front-loaded. This pack does not ship `when_to_use`. The owner's live claude.ai upload/activation test is **UNVERIFIED / pending owner run**.

**Claude Code.** Use the repo folder `claude-code-skill/` (https://github.com/Reghnam/sortic-ip-sentinel-free/tree/main/claude-code-skill). Copy that folder to `~/.claude/skills/sortic-ip-sentinel-free/` or a project's `.claude/skills/sortic-ip-sentinel-free/`. That pack ships `when_to_use`. Combined folded `description` plus `when_to_use` is at most 1,536 characters. The Claude Code zip is `free-ip-sentinel-claude-code-v0.5.83-free.zip`.

## Claude

**claude.ai and Claude Desktop.** Upload `sortic-ip-sentinel-free.zip` from `python3 scripts/build-packs.py` as a custom skill. The zip's only top folder is `sortic-ip-sentinel-free/`, matching `name`. Code execution must be enabled. Source: [How to create custom skills](https://support.claude.com/en/articles/12512198-how-to-create-custom-skills).

**Claude Code.** Copy the repo folder `claude-code-skill/` (https://github.com/Reghnam/sortic-ip-sentinel-free/tree/main/claude-code-skill) to `~/.claude/skills/sortic-ip-sentinel-free/` or a project's `.claude/skills/sortic-ip-sentinel-free/`. Check with `/sortic-ip-sentinel-free` and ask `What skills are available?`. Source: [Extend Claude with skills](https://code.claude.com/docs/en/skills).

```bash
git clone https://github.com/Reghnam/sortic-ip-sentinel-free.git
cp -r sortic-ip-sentinel-free/claude-code-skill ~/.claude/skills/sortic-ip-sentinel-free
```

Project-local: `.claude/skills/sortic-ip-sentinel-free/`. Skills enabled on a claude.ai account sync into Claude Code terminal sessions (v2.1.273+) from the claude.ai upload pack. Local `~/.claude/skills/` still does not auto-upload.

**API.** Follow Anthropic's Skills guide. This page does not add steps. Source: [Using Agent Skills with the API](https://docs.claude.com/en/build-with-claude/skills-guide).

## Authoring rules this package follows
- Progressive disclosure; references one level deep from SKILL.md.
- SKILL.md well under the 500-line body guidance.
- Unix paths only. Prefer instructions over scripts.
- Examples are input → expected intensity (L0/L1/L2/L3). Slogan "Helps with AI topics" stays L0. US IP corpus ticks stay L0. Private-corpus RAG on L3 is sidecar/offline (`references/public-corpus-rag.md`); never bundle / never Bot disk.
- Headless: numbered 1–8; unnamed → default-deliver 1+8 JSON. Eight options, not nine (agent-exposure is item 5).
- Builder-worksheet register (`references/output-language-hygiene.md`).

**Not legal advice. No guarantees. Free only.**
