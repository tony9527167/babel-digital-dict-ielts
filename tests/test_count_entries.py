"""Tests for dictionary entry and cumulative headword counts."""

import pathlib
import tempfile
import unittest

import yaml

import tools.count_entries


class CountEntriesTests(unittest.TestCase):

  def test_counts_unique_headwords_and_requires_fields_in_same_sense(self) -> None:
    counts = tools.count_entries.EntryCounts()
    entries = [
        {
            "headword":
            "colour",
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
            "headword":
            "split",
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
            "headword":
            "sample",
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
            "headword":
            "empty",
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
            "headword":
            "blank",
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
      counts.add(entry)

    self.assertEqual(counts.entries, 6)
    self.assertEqual(counts.headwords, {"colour", "color", "split", "sample", "empty", "blank"})
    self.assertEqual(counts.definitions, {"colour", "split", "sample", "empty", "blank"})
    self.assertEqual(counts.examples, {"colour", "sample", "blank"})
    self.assertEqual(counts.translations, {"colour"})

  def test_reads_other_bucket_and_empty_entries(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      (root / "words.other.yaml").write_text(yaml.safe_dump({"entries": [{"headword": "18"}]}), encoding="utf-8")
      (root / "words.a.yaml").write_text("entries: []\n", encoding="utf-8")

      counts = tools.count_entries.count_entries(root)

      self.assertEqual(counts.entries, 1)
      self.assertEqual(counts.headwords, {"18"})

  def test_missing_files_has_clear_error(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      with self.assertRaisesRegex(SystemExit, "No words"):
        tools.count_entries.count_entries(pathlib.Path(directory))


if __name__ == "__main__":
  unittest.main()
