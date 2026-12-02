# cSpell:ignore aholic phile
"""Oxford parser blacklist applies to every exported source format."""

import json
import pathlib
import tempfile
import unittest

import yaml

import data_sources.oxford.cefr
import data_sources.oxford.parser


class OxfordBlacklistTests(unittest.TestCase):

  def test_blacklist_excludes_exact_headwords_from_json_and_yaml(self) -> None:
    records: list[data_sources.oxford.cefr.Entry] = [{
        "headword": headword,
        "level": None,
        "pos": ["n."],
        "homograph": None,
        "gloss": None,
        "page": 1
    } for headword in ["18", "-aholic", "-core", "-phile", "180", "eighteen", "well-being"]]

    with tempfile.TemporaryDirectory() as directory:
      for filename in [
          "Oxford-Topic-film-and-theatre.html", "The_Oxford_3000_by_CEFR_level.pdf", "Oxford-AWL-sublist01-page01.html"
      ]:
        with self.subTest(filename=filename):
          path = pathlib.Path(directory) / filename
          data_sources.oxford.parser.write_results(path, records)

          exported = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
          document = yaml.safe_load(path.with_suffix(".yaml").read_text(encoding="utf-8"))
          self.assertEqual([entry["headword"] for entry in exported], ["180", "eighteen", "well-being"])
          self.assertEqual([entry["headword"] for entry in document["entries"]], ["180", "eighteen", "well-being"])

    self.assertEqual(len(records), 7)
    document = data_sources.oxford.parser.build_source(records)
    self.assertEqual([entry["headword"] for entry in document["entries"]], ["180", "eighteen", "well-being"])

  def test_phrase_expansion_cannot_reintroduce_blacklisted_headwords(self) -> None:
    records: list[data_sources.oxford.cefr.Entry] = [{
        "headword": "18 (rating)",
        "level": None,
        "pos": [],
        "homograph": None,
        "gloss": None,
        "page": 1
    }]

    document = data_sources.oxford.parser.build_source(records)

    self.assertEqual([entry["headword"] for entry in document["entries"]], ["18 rating"])
