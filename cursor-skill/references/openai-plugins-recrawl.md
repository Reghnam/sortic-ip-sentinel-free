## Rules moved from SKILL.md

Grok Bot install is Save / Plugins enable-per-Bot — not `~/.grok/skills/` (Build).
Three layouts: Skills tab = `SKILL.md` at zip root (desktop/CLI); Agent Plugins = `plugin.json` + `skills/<name>/SKILL.md` (Chat/Work web+mobile — Hold, do not invent overnight); Claude archive = `.claude-plugin/plugin.json` + `skills/<name>/SKILL.md`.
Plugin-portal submit is a method paste; Hold.
- **Plugin-bundled hooks are untrusted until reviewed.**
Installing a plugin on the **web does not deploy** those scripts.
Do not add a plugin manifest hooks entry.
Anthropic `latest` and OpenAI Responses API `skill_reference.version: latest` immediately change production agents.
Grok discovers `~/.agents/skills/` and Claude Code plugins/skills/hooks/`AGENTS.md` with zero config — a skill in those paths is a live channel.
Plugin hooks that receive GROK_PLUGIN_ROOT are not a vault.
- **Workspace-shared plugin / Copilot cloud skill is a publish.**
"Shared with you" plugins are a workspace demo channel.
Walking a Bot through a path (OpenAI Record & Replay / Grok Teach-a-task records window content, ≤10 min) and saving it as a skill is a publish.
ZDR-ineligible OpenAI endpoints include conversations+items, agents, files, vector stores, evals, assistants, threads+messages/runs/steps, chatkit, batches, videos (48h+30d; blocked for MAM/ZDR; Eyes Off still retain), fine-tuning.
Codex implicit invocation is `allow_implicit_invocation` in `agents/openai.yaml` (this pack stays true).
Codex implicit invocation stays `allow_implicit_invocation` in `agents/openai.yaml` (this pack stays true).
