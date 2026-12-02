# cSpell:ignore ecdict
"""Regression tests for local CSV definition imports."""

import csv
import pathlib
import tempfile
import unittest

import tools.merge_data_sources
import tools.merge_ecdict


class DefinitionTests(unittest.TestCase):

  def test_chinese_glosses_match_parts_of_speech(self) -> None:
    glosses = tools.merge_ecdict.parse_translations("vt. 放弃\\nn. 放任\\r\\nvi. 离开\\n[医] 不导入")

    self.assertEqual(glosses, {"verb": "放弃; 离开", "noun": "放任"})

  def test_translation_fill_preserves_curated_values_and_other_languages(self) -> None:
    senses = [
        {
            "id": "apple.1",
            "source_ids": ["ecdict"],
            "translations": {
                "fr": "fruit"
            }
        },
        {
            "id": "apple.2",
            "source_ids": ["ecdict"],
            "translations": {
                "zh-CN": "苹果树"
            }
        },
        {
            "id": "apple.3",
            "source_ids": ["default"]
        },
    ]
    entry = {"headword": "apple", "parts_of_speech": [{"part_of_speech": "noun", "senses": senses}]}

    count = tools.merge_ecdict.fill_translations(entry, {"noun": "苹果"})

    self.assertEqual(count, 1)
    self.assertEqual(senses[0]["translations"], {"fr": "fruit", "zh-CN": "苹果"})
    self.assertEqual(senses[1]["translations"], {"zh-CN": "苹果树"})
    self.assertNotIn("translations", senses[2])
    self.assertEqual(tools.merge_ecdict.fill_translations(entry, {"noun": "苹果"}), 0)

  def test_parses_prefixes_and_newlines_without_guessing(self) -> None:
    definitions = tools.merge_ecdict.parse_definitions(
        "n. a fruit\\nn a fruit.\\ns. pleasant\nv. eat\nunknown. ignore\nunlabelled text")

    self.assertEqual(definitions, [("noun", "a fruit"), ("adjective", "pleasant"), ("verb", "eat")])

  def test_preserves_curated_senses_and_assigns_unique_ids(self) -> None:
    existing = {"id": "apple.2", "definition": "A fruit.", "examples": [{"text": "I ate an apple."}]}
    entry = {"headword": "apple", "parts_of_speech": [{"part_of_speech": "noun", "cefr": "A1", "senses": [existing]}]}

    count = tools.merge_ecdict.fill_entry(entry, [("noun", "a fruit"), ("noun", "a tree"), ("verb", "grow")])

    self.assertEqual(count, 2)
    self.assertEqual(entry["parts_of_speech"][0]["senses"][0], existing)
    self.assertEqual(entry["parts_of_speech"][0]["cefr"], "A1")
    senses = [sense for group in entry["parts_of_speech"] for sense in group["senses"]]
    self.assertEqual([sense["id"] for sense in senses], ["apple.2", "apple.1", "apple.3"])
    self.assertEqual(senses[-1]["source_ids"], ["ecdict"])
    self.assertEqual(tools.merge_ecdict.fill_entry(entry, [("noun", "a tree"), ("verb", "grow")]), 0)

  def test_references_remain_unchanged(self) -> None:
    entry = {"headword": "color", "ref": "colour"}

    self.assertEqual(tools.merge_ecdict.fill_entry(entry, [("noun", "a hue")]), 0)
    self.assertEqual(entry, {"headword": "color", "ref": "colour"})

  def test_csv_merge_dry_run_and_repeat(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      path = root / "words.a.yaml"
      original = ("format: DDDF\nversion: 1\nlanguage: en\nentries:\n"
                  "  - headword: apple\n    parts_of_speech:\n"
                  "      - part_of_speech: noun\n        cefr: A1\n"
                  "  - headword: absent\n")
      path.write_text(original, encoding="utf-8")
      source = root / "source.csv"
      with source.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["word", "definition", "translation"])
        writer.writerow(["APPLE", "n. a fruit, used as food\\nn. a tree", "n. " + "苹果, " * 60])
        writer.writerow(["apple", "n a fruit, used as food"])
        writer.writerow(["unwanted", "n. excluded"])

      preview = tools.merge_ecdict.merge_entries(source, root, True)

      self.assertEqual(path.read_text(encoding="utf-8"), original)
      self.assertEqual(preview["senses added"], 2)

      counts = tools.merge_ecdict.merge_entries(source, root, False)
      document = tools.merge_data_sources.load_document(path)
      first_run = path.read_bytes()
      self.assertTrue(all(line == line.rstrip() for line in path.read_text(encoding="utf-8").splitlines()))
      repeat = tools.merge_ecdict.merge_entries(source, root, False)

      self.assertEqual(counts["files updated"], 1)
      self.assertEqual(counts["headwords without usable definitions"], 1)
      self.assertEqual(document["sources"][0]["id"], "ecdict")
      self.assertEqual(counts["Chinese translations added"], 2)
      self.assertIn("zh-CN", document["translations"])
      self.assertEqual(len(document["entries"]), 2)
      self.assertEqual(repeat["files updated"], 0)
      self.assertEqual(path.read_bytes(), first_run)

      document["entries"][0]["parts_of_speech"][0]["senses"][0].pop("translations")
      path.write_text(tools.merge_data_sources.render(document), encoding="utf-8")
      backfill = tools.merge_ecdict.merge_entries(source, root, False)

      self.assertEqual(backfill["senses added"], 0)
      self.assertEqual(backfill["Chinese translations added"], 1)
      self.assertEqual(backfill["files updated"], 1)

  def test_rejects_invalid_inputs(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      source = root / "invalid.csv"
      source.write_text("word,translation\napple,fruit\n", encoding="utf-8")

      with self.assertRaisesRegex(ValueError, "word and definition"):
        tools.merge_ecdict.load_definitions(source, {"apple"})
      with self.assertRaisesRegex(ValueError, "no entry YAML"):
        tools.merge_ecdict.merge_entries(source, root, False)


if __name__ == "__main__":
  unittest.main()
