"""Regression tests for the Oxford vocabulary parser."""

import json
import unittest
import pathlib
import tempfile

import yaml

import parser
import data_sources.oxford.cefr


class ParserTests(unittest.TestCase):

  def test_parse_entry_preserves_homograph_and_gloss(self) -> None:
    self.assertEqual(data_sources.oxford.cefr.parse_entry("last1 (final) det.", "A1", 1), {
        "headword": "last",
        "level": "A1",
        "pos": ["det."],
        "homograph": 1,
        "gloss": "final",
        "page": 1,
    })

  def test_parse_entry_rejects_missing_level(self) -> None:
    with self.assertRaises(ValueError):
      data_sources.oxford.cefr.parse_entry("apple n.", None, 1)

  def test_source_merges_parts_levels_and_distinct_glosses(self) -> None:
    entries = [
        data_sources.oxford.cefr.parse_entry("last1 (final) det., adv.", "B2", 1),
        data_sources.oxford.cefr.parse_entry("last2 (previous) det.", "A1", 2),
        data_sources.oxford.cefr.parse_entry("last1 (final) det.", "B1", 3),
        data_sources.oxford.cefr.parse_entry("last1 (taking time) v.", "A2", 4),
        data_sources.oxford.cefr.parse_entry("apple n.", "A1", 4),
    ]
    source = parser.build_source(entries)

    self.assertEqual({
        key: value
        for key, value in source.items() if key != "entries"
    }, {
        "format": "DDDF",
        "version": 1,
        "language": "en",
        "sources": [parser.OXFORD_SOURCE]
    })
    last, apple = source["entries"]

    self.assertEqual(last["headword"], "last")
    determiner, adverb, verb = last["parts_of_speech"]

    self.assertEqual(
        determiner, {
            "part_of_speech":
            "determiner",
            "cefr":
            "A1",
            "senses": [
                {
                    "definition": "final",
                    "source_ids": ["oxford"],
                    "id": "last.1"
                },
                {
                    "definition": "previous",
                    "source_ids": ["oxford"],
                    "id": "last.2"
                },
            ]
        })
    self.assertEqual(adverb["cefr"], "B2")
    self.assertEqual(verb["senses"], [{"definition": "taking time", "source_ids": ["oxford"], "id": "last.4"}])
    self.assertEqual(apple, {
        "headword": "apple",
        "source_ids": ["oxford"],
        "parts_of_speech": [{
            "part_of_speech": "noun",
            "cefr": "A1"
        }]
    })
    self.assertEqual(entries[0]["homograph"], 1)
    self.assertEqual(entries[0]["page"], 1)

  def test_write_results_preserves_json_and_round_trips_yaml(self) -> None:
    entries = [
        data_sources.oxford.cefr.parse_entry("yes (true: yes) exclam.", "A1", 1),
        data_sources.oxford.cefr.parse_entry("apple n.", "A1", 1)
    ]

    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "The_Oxford_3000_by_CEFR_level.pdf"
      parser.write_results(path, entries)

      self.assertEqual(
          path.with_suffix(".json").read_text(encoding="utf-8"),
          json.dumps(entries, ensure_ascii=False, indent=2) + "\n")
      text = path.with_suffix(".yaml").read_text(encoding="utf-8")

      self.assertEqual(yaml.safe_load(text), parser.build_source(entries, "oxford-3000"))
      self.assertIn("\n\nentries:\n  - headword:", text)
      self.assertIn("\n\n  - headword: apple", text)
      self.assertNotIn("parts_of_speech:\n\n", text)
      self.assertNotIn("senses:\n\n", text)

  def test_empty_source(self) -> None:
    self.assertEqual(parser.build_source([])["entries"], [])

  def test_vocabulary_membership_uses_actual_source_list(self) -> None:
    entries = [data_sources.oxford.cefr.parse_entry("apple n.", "A1", 1)]

    for filename, expected in (
        ("2026-12-02.The_Oxford_3000_by_CEFR_level.pdf", "oxford-3000"),
        ("2026-12-02.The_Oxford_5000_by_CEFR_level.pdf", "oxford-5000"),
        ("2026-12-02.OPAL_written-single-words.pdf", "oxford-opal"),
        ("2026-12-02.OPAL_spoken-phrases.pdf", "oxford-opal"),
        ("2026-12-02.Oxford-Phrase-List.pdf", "oxford-phrase-list"),
    ):
      with self.subTest(filename=filename):
        identifier = parser.vocabulary_list_for_path(pathlib.Path(filename))

        self.assertEqual(identifier, expected)
        source = parser.build_source(entries, identifier)

        self.assertEqual(source["entries"][0]["vocabulary_lists"], [expected])
        self.assertNotIn("vocabulary_lists", entries[0])

    with self.assertRaisesRegex(ValueError, "Unsupported Oxford vocabulary list"):
      parser.vocabulary_list_for_path(pathlib.Path("unknown.pdf"))

  def test_pdf_output_matches_saved_entries(self) -> None:
    for path in sorted(pathlib.Path(__file__).parent.glob("*.The_Oxford_*_by_CEFR_level.pdf")):
      with self.subTest(pdf=path.name):
        expected = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))

        self.assertEqual(parser.parse_pdf(path), expected)


if __name__ == "__main__":
  unittest.main()
