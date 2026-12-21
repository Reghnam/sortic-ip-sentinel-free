# SorticAI Free IP Sentinel — Claude Code (v0.5.83-free)

Claude Code pack (`claude-code-skill/`). Copy this folder to install. The claude.ai, Claude Desktop, and Skills API upload pack is [`claude-skill/`](../claude-skill/), built as `sortic-ip-sentinel-free.zip`. That upload pack keeps `name` and `description` only, caps `description` at 1,024 characters, and does not ship `when_to_use`.

This pack ships `when_to_use`. Combined folded `description` plus `when_to_use` stays at or under 1,536 characters.

The owner's live claude.ai upload/activation test is **UNVERIFIED / pending owner run**.

`references/` is **bundled**. One copy is a complete skill.

## Install

```bash
git clone https://github.com/Reghnam/sortic-ip-sentinel-free.git
cp -r sortic-ip-sentinel-free/claude-code-skill ~/.claude/skills/sortic-ip-sentinel-free/
```

Project-local: `.claude/skills/sortic-ip-sentinel-free/`.

Check with `/sortic-ip-sentinel-free` and ask `What skills are available?`. Source: [Extend Claude with skills](https://code.claude.com/docs/en/skills).

Zip from `python3 scripts/build-packs.py`: `free-ip-sentinel-claude-code-v0.5.83-free.zip`. `SKILL.md` sits at the zip root.

**Not legal advice. No guarantees. Free only.**
