"""Check canonical vocabulary and source-specific part-of-speech conversions."""

import unittest

import data_sources.oxford.vocabulary
import tools.dddf_pos


class PartOfSpeechTests(unittest.TestCase):

  def test_source_labels_use_named_constants(self) -> None:
    self.assertEqual(tools.dddf_pos.POS_NOUN, "n.")
    self.assertEqual(tools.dddf_pos.PARTS_OF_SPEECH[tools.dddf_pos.POS_NOUN], "noun")
    self.assertEqual(data_sources.oxford.vocabulary.POS_ABBREVIATIONS["n."], tools.dddf_pos.POS_NOUN)

  def test_canonical_names_are_unique(self) -> None:
    names = list(tools.dddf_pos.PARTS_OF_SPEECH.values())

    self.assertEqual(len(names), len(set(names)))

  def test_source_mappings_only_target_canonical_abbreviations(self) -> None:
    for label, abbreviation in data_sources.oxford.vocabulary.POS_ABBREVIATIONS.items():
      with self.subTest(label=label):
        self.assertIn(abbreviation, tools.dddf_pos.PARTS_OF_SPEECH)

  def test_oxford_preserves_specific_word_classes(self) -> None:
    for label in ("modal v.", "auxiliary v.", "phrasal v.", "linking v.", "indefinite article", "definite article",
                  "infinitive marker"):
      with self.subTest(label=label):
        abbreviation = data_sources.oxford.vocabulary.POS_ABBREVIATIONS[label]

        self.assertEqual(data_sources.oxford.vocabulary.POS_NAMES[label], tools.dddf_pos.PARTS_OF_SPEECH[abbreviation])


if __name__ == "__main__":
  unittest.main()
