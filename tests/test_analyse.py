"""Tests for dictionary analysis and cumulative headword coverage."""

import pathlib
import tempfile
import unittest

import yaml

import tools.analyse


class CountEntriesTests(unittest.TestCase):

  def test_pos_counts_unique_headwords_without_phrases_or_references(self) -> None:
    counts = tools.analyse.EntryCounts()
    entry = {
        "headword": "sample",
        "parts_of_speech": [{"part_of_speech": "noun"}, {"part_of_speech": "verb"},
                            {"part_of_speech": " "}, {}],
    }

    counts.add(entry)
    counts.add(entry)
    counts.add({"headword": "specimen", "parts_of_speech": [{"part_of_speech": "noun"}]})
    counts.add({"headword": "sample size", "parts_of_speech": [{"part_of_speech": "noun"}]})
    counts.add({"headword": "samples", "ref": "sample", "parts_of_speech": [{"part_of_speech": "noun"}]})

    self.assertEqual(counts.pos, {"noun": {"sample", "specimen"}, "verb": {"sample"}})

  def test_excludes_phrases_and_counts_unique_category_membership(self) -> None:
    counts = tools.analyse.EntryCounts()
    entry = {
        "headword": "aardvark",
        "topics": ["Animals", "Animals - Mammals", "The natural world - Wildlife"],
        "parts_of_speech": [{
            "part_of_speech": "noun",
            "cefr": "C2"
        }],
    }

    counts.add(entry)
    counts.add(entry)
    counts.add({"headword": "afghan hound", "topics": ["Animals"], "vocabulary_lists": ["oxford-5000"]})

    self.assertEqual(counts.entries, 3)
    self.assertEqual(counts.headwords, {"aardvark"})
    self.assertEqual(counts.cefr, {"aardvark": "C2"})
    self.assertEqual(counts.topics, {"Animals": {"aardvark"}, "The natural world": {"aardvark"}})

  def test_topic_cefr_uses_earliest_level_across_records(self) -> None:
    counts = tools.analyse.EntryCounts()

    counts.add({
        "headword": "sample",
        "topics": ["Science and technology"],
        "parts_of_speech": [{
            "part_of_speech": "noun",
            "cefr": "C2"
        }]
    })
    counts.add({"headword": "sample", "parts_of_speech": [{"part_of_speech": "verb", "cefr": "B2"}]})
    counts.add({"headword": "unlabelled", "topics": ["Animals"]})

    self.assertEqual(counts.cefr, {"sample": "B2"})

  def test_cefr_uses_earliest_level_and_coverage_requires_pos_and_ipa(self) -> None:
    counts = tools.analyse.EntryCounts()
    entry = {
        "headword": "sample",
        "vocabulary_lists": ["oxford-5000"],
        "parts_of_speech": [
            {
                "cefr": "C1",
                "senses": [{
                    "definition": "a specimen",
                    "examples": [{
                        "text": "A sample."
                    }]
                }]
            },
            {
                "part_of_speech": "verb",
                "cefr": "B2"
            },
        ],
    }

    counts.add(entry)

    self.assertEqual(counts.cefr, {"sample": "B2"})
    self.assertEqual(counts.definitions, set())
    self.assertEqual(counts.examples, set())

    entry["parts_of_speech"][0]["part_of_speech"] = "noun"
    counts.add(entry)

    self.assertEqual(counts.definitions, {"sample"})
    self.assertEqual(counts.examples, set())

    entry["ipa"] = "sample"
    counts.add(entry)
    counts.add({"headword": "sample", "parts_of_speech": [{"cefr": "A2"}]})
    counts.add({"headword": "unknown", "vocabulary_lists": ["oxford-3000"], "parts_of_speech": [{"cefr": "invalid"}]})

    self.assertEqual(counts.examples, {"sample"})
    self.assertEqual(counts.cefr, {"sample": "A2", "unknown": "Other"})

  def test_counts_unique_headwords_and_requires_fields_in_same_sense(self) -> None:
    counts = tools.analyse.EntryCounts()
    entries = [
        {
            "headword": "colour",
            "parts_of_speech": [{
                "senses": [{
                    "definition": "a shade",
                    "examples": [{
                        "text": "A bright colour."
                    }],
                    "translations": {
                        "zh-CN": "颜色"
                    }
                }, {
                    "definition": "another shade"
                }]
            }]
        },
        {
            "headword": "colour"
        },
        {
            "headword": "color",
            "ref": "colour"
        },
        {
            "headword": "split",
            "parts_of_speech": [{
                "senses": [{
                    "definition": "divide"
                }, {
                    "examples": [{
                        "text": "They split."
                    }],
                    "translations": {
                        "zh-CN": "分开"
                    }
                }]
            }]
        },
        {
            "headword": "sample",
            "parts_of_speech": [{
                "senses": [{
                    "definition": "an instance",
                    "examples": [{
                        "text": "A sample."
                    }]
                }, {
                    "translations": {
                        "zh-CN": "样本"
                    }
                }]
            }]
        },
        {
            "headword": "empty",
            "parts_of_speech": [{
                "senses": [{
                    "definition": " ",
                    "examples": [{
                        "text": "Example."
                    }]
                }, {
                    "definition": "vacant",
                    "examples": [{
                        "text": " "
                    }],
                    "translations": {
                        "zh-CN": "空"
                    }
                }]
            }]
        },
        {
            "headword": "blank",
            "parts_of_speech": [{
                "senses": [{
                    "definition": "unmarked",
                    "examples": [{
                        "text": "A blank page."
                    }],
                    "translations": {
                        "zh-CN": " "
                    }
                }]
            }]
        },
    ]

    for entry in entries:
      entry["ipa"] = "sample"
      for part in entry.get("parts_of_speech", []):
        part["part_of_speech"] = "noun"
      counts.add(entry)

    self.assertEqual(counts.entries, 6)
    self.assertEqual(counts.headwords, {"colour", "color", "split", "sample", "empty", "blank"})
    self.assertEqual(counts.definitions, {"colour", "split", "sample", "empty", "blank"})
    self.assertEqual(counts.examples, {"colour", "sample", "blank"})
    self.assertEqual(counts.cefr, {})

  def test_reads_other_bucket_and_empty_entries(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      (root / "words.other.yaml").write_text(yaml.safe_dump({"entries": [{"headword": "18"}]}), encoding="utf-8")
      (root / "words.a.yaml").write_text("entries: []\n", encoding="utf-8")

      counts = tools.analyse.count_entries(root)

      self.assertEqual(counts.entries, 1)
      self.assertEqual(counts.headwords, {"18"})

  def test_missing_files_has_clear_error(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      with self.assertRaisesRegex(SystemExit, "No words"):
        tools.analyse.count_entries(pathlib.Path(directory))


if __name__ == "__main__":
  unittest.main()
