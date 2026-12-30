# SKILL.md token budget

Measured 2026-12-30. Tokenizer: tiktoken 0.14.0, encoding `o200k_base`. Bytes are `len(path.read_bytes())`. Lines are `splitlines()` counts.

| File | Bytes | Lines | Tokens |
| --- | ---: | ---: | ---: |
| `SKILL.md` | 80512 | 343 | 18545 |
| `chatgpt-skill/SKILL.md` | 79588 | 337 | 18312 |
| `claude-skill/SKILL.md` | 79203 | 328 | 18187 |
| `claude-code-skill/SKILL.md` | 79743 | 330 | 18311 |
| `cursor-skill/SKILL.md` | 80512 | 343 | 18545 |
| `grok-skill/SKILL.md` | 80512 | 343 | 18545 |

The Agent Skills specification recommends keeping SKILL.md under 5,000 tokens (https://agentskills.io/specification).

Re-measure:

```
pip install tiktoken==0.14.0 && python3 -c "import tiktoken; from pathlib import Path; enc=tiktoken.get_encoding('o200k_base'); files=['SKILL.md','chatgpt-skill/SKILL.md','claude-skill/SKILL.md','claude-code-skill/SKILL.md','cursor-skill/SKILL.md','grok-skill/SKILL.md']; [print(f, len(Path(f).read_bytes()), len(Path(f).read_text(encoding='utf-8').splitlines()), len(enc.encode(Path(f).read_text(encoding='utf-8'))), sep='\t') for f in files]"
```
