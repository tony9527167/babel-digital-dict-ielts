"""Regression tests for the Oxford vocabulary parser."""

import json
import unittest
import pathlib

import parser


class ParserTests(unittest.TestCase):

  def test_parse_entry_preserves_homograph_and_gloss(self) -> None:
    self.assertEqual(parser.parse_entry("last1 (final) det.", "A1", 1), {
        "headword": "last",
        "level": "A1",
        "pos": ["det."],
        "homograph": 1,
        "gloss": "final",
        "page": 1,
    })

  def test_parse_entry_rejects_missing_level(self) -> None:
    with self.assertRaises(ValueError):
      parser.parse_entry("apple n.", None, 1)

  def test_pdf_output_matches_saved_entries(self) -> None:
    for path in sorted(pathlib.Path(__file__).parent.glob("*.pdf")):
      with self.subTest(pdf=path.name):
        expected = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(parser.parse_pdf(path), expected)


if __name__ == "__main__":
  unittest.main()
