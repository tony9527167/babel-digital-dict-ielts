"""Tests for dictionary coverage of Oxford vocabulary."""

import json
import pathlib
import tempfile
import unittest

import tools.check_oxford_coverage


class CoverageTests(unittest.TestCase):

  def test_counts_unique_headwords_and_spelling_references(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      (root / "words.a.yaml").write_text(
          "entries:\n  - headword: a\n  - headword: colour\n"
          "  - headword: color\n    ref: colour\n",
          encoding="utf-8")

      for filename, words in [("first.json", ["a, an", "COLOR", "absent", "absent"]),
                              ("second.json", ["absent", "  colour  ", "another"])]:
        (root / filename).write_text(json.dumps([{"headword": word} for word in words]), encoding="utf-8")

      report = tools.check_oxford_coverage.check_coverage(root, root)

    self.assertEqual(report["dictionary_headwords"], 3)
    self.assertEqual(report["dictionary"], {"words": 2, "headwords": 3, "exclusive_words": 0, "exclusive_headwords": 0})
    self.assertEqual(report["oxford"], {"words": 7, "headwords": 6, "exclusive_words": 4, "exclusive_headwords": 3})
    self.assertEqual(report["total"], 6)
    self.assertEqual(report["found"], 3)
    self.assertEqual(report["missing"], ["absent", "an", "another"])
    self.assertEqual(report["sources"][0]["missing"], ["absent", "an"])
    self.assertEqual(report["sources"][1]["missing"], ["absent", "another"])

  def test_dictionary_exclusives_include_references_but_not_inflections(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      (root / "words.a.yaml").write_text(
          "entries:\n  - headword: walk\n    word_forms:\n      - form: walked\n"
          "  - headword: colour\n  - headword: color\n    ref: colour\n"
          "  - headword: ' ICE   CREAM '\n",
          encoding="utf-8")
      (root / "first.json").write_text(json.dumps([{
          "headword": "walked"
      }, {
          "headword": "ice cream"
      }]),
                                       encoding="utf-8")

      report = tools.check_oxford_coverage.check_coverage(root, root)

    self.assertEqual(report["dictionary"], {"words": 3, "headwords": 4, "exclusive_words": 2, "exclusive_headwords": 3})
    self.assertEqual(report["dictionary_only"], ["color", "colour", "walk"])
    self.assertEqual(report["oxford"], {"words": 2, "headwords": 2, "exclusive_words": 1, "exclusive_headwords": 1})

  def test_empty_vocabularies(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      (root / "words.a.yaml").write_text("entries: []\n", encoding="utf-8")
      (root / "first.json").write_text("[]\n", encoding="utf-8")

      report = tools.check_oxford_coverage.check_coverage(root, root)

    for key in ("dictionary", "oxford"):
      self.assertEqual(report[key], {"words": 0, "headwords": 0, "exclusive_words": 0, "exclusive_headwords": 0})

  def test_matching_ignores_marks_and_trailing_parts_of_speech(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      (root / "words.a.yaml").write_text(
          "entries:\n  - headword: Wi-Fi\n  - headword: per cent\n  - headword: \"o'clock\"\n", encoding="utf-8")
      words = [{"headword": "wi-fi\u2122"}, {"headword": "per cent noun.,"}, {"headword": "o\u2019clock"}]
      (root / "first.json").write_text(json.dumps(words), encoding="utf-8")

      report = tools.check_oxford_coverage.check_coverage(root, root)

    self.assertEqual(report["missing"], [])

  def test_rejects_missing_dictionary_files(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      with self.assertRaisesRegex(ValueError, "No words"):
        tools.check_oxford_coverage.check_coverage(pathlib.Path(directory), pathlib.Path(directory))

  def test_rejects_missing_oxford_files(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      (root / "words.a.yaml").write_text("entries: []\n", encoding="utf-8")

      with self.assertRaisesRegex(ValueError, "No Oxford JSON"):
        tools.check_oxford_coverage.check_coverage(root, root)
