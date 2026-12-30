# SKILL.md token budget

Measured 2026-12-30. Tokenizer: tiktoken 0.14.0, encoding `o200k_base`. Bytes are `len(path.read_bytes())`. Lines are `splitlines()` counts.

The Bytes, Lines, and Tokens columns are whole files, frontmatter included. Body tokens count only the body: the text after the closing `---` line of the leading YAML frontmatter, which opens on line 1 with `---`.

| File | Bytes | Lines | Tokens | Body tokens |
| --- | ---: | ---: | ---: | ---: |
| `SKILL.md` | 80512 | 343 | 18545 | 17955 |
| `chatgpt-skill/SKILL.md` | 79588 | 337 | 18312 | 17955 |
| `claude-skill/SKILL.md` | 79203 | 328 | 18187 | 17955 |
| `claude-code-skill/SKILL.md` | 79743 | 330 | 18311 | 17955 |
| `cursor-skill/SKILL.md` | 80512 | 343 | 18545 | 17955 |
| `grok-skill/SKILL.md` | 80512 | 343 | 18545 | 17955 |

The Agent Skills specification (https://agentskills.io/specification, Progressive disclosure section) recommends under 5,000 tokens for the SKILL.md body (the instructions loaded when the skill is activated) and keeping the main SKILL.md under 500 lines.

Re-measure (body is the text after the closing `---` line of the leading YAML frontmatter that opens on line 1 with `---`):

```
pip install tiktoken==0.14.0
python3 - <<'PY'
import tiktoken
from pathlib import Path

enc = tiktoken.get_encoding("o200k_base")
files = [
    "SKILL.md",
    "chatgpt-skill/SKILL.md",
    "claude-skill/SKILL.md",
    "claude-code-skill/SKILL.md",
    "cursor-skill/SKILL.md",
    "grok-skill/SKILL.md",
]

def body_text(text):
    lines = text.splitlines(keepends=True)
    close = next(i for i, line in enumerate(lines[1:], 1) if line.rstrip("\n") == "---")
    return "".join(lines[close + 1 :])

for rel in files:
    path = Path(rel)
    text = path.read_text(encoding="utf-8")
    print(
        rel,
        len(path.read_bytes()),
        len(text.splitlines()),
        len(enc.encode(text)),
        len(enc.encode(body_text(text))),
        sep="\t",
    )
PY
```
