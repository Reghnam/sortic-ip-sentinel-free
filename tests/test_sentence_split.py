"""Sentence splits stay off abbreviations, versions, refs, and quotes."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sentence_split  # noqa: E402


class SentenceSplitTests(unittest.TestCase):
    def test_abbreviations(self) -> None:
        text = "See e.g. the note and i.e. the exception. Talk to Dr. Smith about U.S. law."
        self.assertEqual(
            sentence_split.split_sentences(text),
            [
                "See e.g. the note and i.e. the exception.",
                "Talk to Dr. Smith about U.S. law.",
            ],
        )
        self.assertEqual(
            sentence_split.split_sentences("Read the notes, etc. Then file it."),
            ["Read the notes, etc. Then file it."],
        )

    def test_version_numbers(self) -> None:
        text = "Latest is 0.171.0 today. The tag is v1.0.89. Raw lead is 2.1.330 and has no date."
        self.assertEqual(
            sentence_split.split_sentences(text),
            [
                "Latest is 0.171.0 today.",
                "The tag is v1.0.89.",
                "Raw lead is 2.1.330 and has no date.",
            ],
        )
        self.assertEqual(
            sentence_split.split_sentences("Pin v2.1.330+ in the header."),
            ["Pin v2.1.330+ in the header."],
        )

    def test_file_line_refs(self) -> None:
        text = "See SKILL.md:28 before editing. Then read scripts/check-hygiene.py:630."
        self.assertEqual(
            sentence_split.split_sentences(text),
            [
                "See SKILL.md:28 before editing.",
                "Then read scripts/check-hygiene.py:630.",
            ],
        )
        self.assertEqual(
            sentence_split.split_sentences("The note is in references/public-corpus-rag.md:7 today."),
            ["The note is in references/public-corpus-rag.md:7 today."],
        )

    def test_decimals(self) -> None:
        text = "The rate is 3.14 percent. Stop there."
        self.assertEqual(
            sentence_split.split_sentences(text),
            ["The rate is 3.14 percent.", "Stop there."],
        )

    def test_urls(self) -> None:
        text = (
            "Fetch https://docs.x.ai/build/features/headless now. "
            "Then open www.example.com/a.b/path."
        )
        self.assertEqual(
            sentence_split.split_sentences(text),
            [
                "Fetch https://docs.x.ai/build/features/headless now.",
                "Then open www.example.com/a.b/path.",
            ],
        )
        self.assertEqual(
            sentence_split.split_sentences("The page docs.x.ai/build/features/headless stays 404."),
            ["The page docs.x.ai/build/features/headless stays 404."],
        )

    def test_code_spans(self) -> None:
        text = "Use `foo.bar.baz` here. Then run `v1.0.89` once."
        self.assertEqual(
            sentence_split.split_sentences(text),
            ["Use `foo.bar.baz` here.", "Then run `v1.0.89` once."],
        )

    def test_list_markers(self) -> None:
        text = "1. Do not send the deck. 2. Do not publish the repo."
        self.assertEqual(
            sentence_split.split_sentences(text),
            ["1. Do not send the deck.", "2. Do not publish the repo."],
        )
        numbered = "Do this first.\n1. Do not send.\n2. Do not publish."
        self.assertEqual(
            sentence_split.split_sentences(numbered),
            ["Do this first.", "1. Do not send.", "2. Do not publish."],
        )

    def test_quoted_periods(self) -> None:
        text = 'Stop now. He said "Do not send. Do not publish."'
        self.assertEqual(
            sentence_split.split_sentences(text),
            ["Stop now.", 'He said "Do not send. Do not publish."'],
        )
        wrapped = "Keep 'Protect the IP. The body is under 500 lines.' verbatim."
        self.assertEqual(sentence_split.split_sentences(wrapped), [wrapped])

    def test_semicolons_do_not_split(self) -> None:
        text = "NO_DELTA (spill is still a paste; a failed write still sends a preview). Next sentence."
        self.assertEqual(
            sentence_split.split_sentences(text),
            [
                "NO_DELTA (spill is still a paste; a failed write still sends a preview).",
                "Next sentence.",
            ],
        )

    def test_ordinary_sentences_still_split(self) -> None:
        text = "Do not send the deck. Do not publish the repo."
        self.assertEqual(
            sentence_split.split_sentences(text),
            ["Do not send the deck.", "Do not publish the repo."],
        )

    def test_empty_and_none_inputs_return_no_sentences(self) -> None:
        self.assertEqual(sentence_split.split_sentences(""), [])
        self.assertEqual(sentence_split.split_sentences(" \n\t"), [])
        self.assertEqual(sentence_split.split_sentences(None), [])

    def test_private_use_token_text_round_trips_without_crashing(self) -> None:
        marker = "\ue0000\ue001"
        text = f"Keep {marker} unchanged. Then continue."
        self.assertEqual(
            sentence_split.split_sentences(text),
            [f"Keep {marker} unchanged.", "Then continue."],
        )

    def test_unicode_sentence_marks_and_quotes(self) -> None:
        text = "準備完了。 次へ！ 最後？"
        self.assertEqual(
            sentence_split.split_sentences(text),
            ["準備完了。", "次へ！", "最後？"],
        )
        quoted = "Start. She said “待って。 続けて！” Then left."
        self.assertEqual(
            sentence_split.split_sentences(quoted),
            ["Start.", "She said “待って。 続けて！” Then left."],
        )

    def test_decline_prompt_stays_one_sentence(self) -> None:
        text = 'Protect the IP. The body is under 500 lines. — decline'
        self.assertEqual(sentence_split.split_sentences(text), [text])


    def test_month_and_no_boundary_directions(self) -> None:
        """Month abbreviations and No. split only before a capital clause."""
        self.assertEqual(
            sentence_split.split_sentences(
                "No release dated 30 Oct. A missing 30 Oct tag is not a new policy."
            ),
            [
                "No release dated 30 Oct.",
                "A missing 30 Oct tag is not a new policy.",
            ],
        )
        self.assertEqual(
            sentence_split.split_sentences("No. A missing tag is not a new policy."),
            ["No.", "A missing tag is not a new policy."],
        )
        for text in (
            "No. 5 is the item.",
            "No. further detail stays in this note.",
            "dated 23 Nov. release stays the recorded line.",
            "Pin v1.0.89 (17 Nov.) in the note.",
        ):
            self.assertEqual(sentence_split.split_sentences(text), [text])

    def test_qa_month_merges_split_before_a_capital(self) -> None:
        cases = (
            'Codex changelog newest dated item this read is still 14 Oct. A missing later entry is not a new policy.',
            'No release dated 30 Oct. A missing 30 Oct tag is not a new policy.',
            'The generated page dates that lead 30 Oct. Agreeing on the version is one version.',
            'No stable tag dated 3 Nov. Commits after Latest are not a new CLI.',
            'No stable tag dated 9 Nov. Raw CHANGELOG.md still leads with **2.1.319** and has no date.',
            'Its last-modified date is 11 Nov. That file is not the public page.',
            'The first row of the releases list is a prerelease published 14 Nov. That row is not the Latest badge.',
            'Its last-modified date is 13 Nov. The next number returned 404.',
            'No row is dated 30 Nov. The first row is still a prerelease published 27 Nov and is not the Latest badge.',
            'Do not replace the recorded line **v1.0.92** dated 19 Nov. Two 403s are not agreement.',
            'No release dated 19 Oct. A bug-fix-only line is not a new policy.',
            'No release dated 20 Oct. A scheduling note after the last tip is not a skill update.',
            'No release dated 30 Oct. Do not copy a model name.',
            'No note dated 28, 29, or 30 Oct. A later link is not a skill note.',
            'No release dated 30 Oct. No release dated 31 Oct. A status-watch page that repeats that number is not a new CLI.',
            'The generated page dates that lead 31 Oct. Do not invent a date on the raw heading.',
            'No note dated 31 Oct. Seeing the same link again is not a new publish.',
            'No release dated 1 Nov. Commits on main after that tag are not a new CLI.',
            'The rows above that badge are prereleases, including alphas published 9 Nov. An alpha published after the Latest date is not a 10 Nov stable CLI.',
            'No release dated 11 Nov. A second read of the same Latest is not a new binary.',
            'No stable tag dated 30 Nov. No row on this page is dated 28 Nov. No row on this page is dated 29 Nov. No row on this page is dated 30 Nov. The first row is still a prerelease published 27 Nov. That row is not the Latest badge.',
            'No row is dated 30 Nov. The first row is still a 27 Nov prerelease and is not the badge.',
            'No release dated 30 Nov. A 30 Nov read of that heading is not a new binary.',
            'No stable tag dated 30 Nov. No row is dated 30 Nov. The first row is still a 27 Nov prerelease and is not the Latest badge.',
            'There is an Anthropic release dated 25 Nov. No Anthropic release dated 30 Nov. Do not invent a date on the raw heading.',
            'No stable tag dated 14 Nov. Codex implicit invocation is allow_implicit_invocation in this file and stays true.',
            'No release dated 14 Nov. Do not copy the changelog bullets.',
        )
        self.assertEqual(len(cases), 27)
        for text in cases:
            parts = sentence_split.split_sentences(text)
            self.assertGreater(len(parts), 1, text)
            joined = " ".join(parts)
            self.assertEqual(text.split(), joined.split())

    def test_decline_marker_with_trailing_parenthetical(self) -> None:
        text = "Protect the IP. The week pack exports the chats. — **decline** (no names, no duration, no links)."
        self.assertEqual(sentence_split.split_sentences(text), [text])

    def test_round_trip_keeps_every_token(self) -> None:
        text = "See e.g. the note. Latest is 0.171.0 today. No release dated 30 Oct. A missing tag is not a policy."
        parts = sentence_split.split_sentences(text)
        self.assertEqual(text.split(), [tok for part in parts for tok in part.split()])

if __name__ == "__main__":
    unittest.main()
