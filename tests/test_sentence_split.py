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

    def test_decline_prompt_stays_one_sentence(self) -> None:
        text = 'Protect the IP. The body is under 500 lines. — decline'
        self.assertEqual(sentence_split.split_sentences(text), [text])


if __name__ == "__main__":
    unittest.main()
