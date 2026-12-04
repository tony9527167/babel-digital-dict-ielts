# cSpell:ignore aholic phile
"""Oxford headword length filtering applies to every exported source format."""

import json
import pathlib
import tempfile
import unittest

import yaml

import data_sources.oxford.cefr
import data_sources.oxford.parser


class OxfordHeadwordFilterTests(unittest.TestCase):

  def test_length_filter_keeps_suffixes_and_numbers_in_json_and_yaml(self) -> None:
    records: list[data_sources.oxford.cefr.Entry] = [{
        "headword": headword,
        "level": None,
        "pos": ["n."],
        "homograph": None,
        "gloss": None,
        "page": 1
    } for headword in ["", "a", "I", "-", "18", "-aholic", "-core", "-phile", "180", "eighteen", "well-being"]]

    expected = ["18", "-aholic", "-core", "-phile", "180", "eighteen", "well-being"]

    with tempfile.TemporaryDirectory() as directory:
      for filename in [
          "Oxford-Topic-film-and-theatre.html", "oxford3000-5000.html", "Oxford-AWL-sublist01-page01.html"
      ]:
        with self.subTest(filename=filename):
          path = pathlib.Path(directory) / filename
          data_sources.oxford.parser.write_results(path, records)

          exported = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
          document = yaml.safe_load(path.with_suffix(".yaml").read_text(encoding="utf-8"))
          self.assertEqual([entry["headword"] for entry in exported], expected)
          self.assertEqual([entry["headword"] for entry in document["entries"]], expected)

    self.assertEqual(len(records), 11)
    document = data_sources.oxford.parser.build_source(records)
    self.assertEqual([entry["headword"] for entry in document["entries"]], expected)

  def test_phrase_expansion_keeps_two_character_headwords(self) -> None:
    records: list[data_sources.oxford.cefr.Entry] = [{
        "headword": "18 (rating)",
        "level": None,
        "pos": [],
        "homograph": None,
        "gloss": None,
        "page": 1
    }]

    document = data_sources.oxford.parser.build_source(records)

    self.assertEqual([entry["headword"] for entry in document["entries"]], ["18", "18 rating"])

  def test_phrase_expansion_excludes_single_character_headwords(self) -> None:
    records: list[data_sources.oxford.cefr.Entry] = [{
        "headword": "a (rating)",
        "level": None,
        "pos": [],
        "homograph": None,
        "gloss": None,
        "page": 1
    }]

    document = data_sources.oxford.parser.build_source(records)

    self.assertEqual([entry["headword"] for entry in document["entries"]], ["a rating"])
