"""Check canonical vocabulary and source-specific part-of-speech conversions."""

import unittest

import data_sources.oxford.vocabulary
import tools.dddf_pos
import tools.merge_ecdict


class PartOfSpeechTests(unittest.TestCase):

  def test_source_labels_use_named_constants(self) -> None:
    self.assertEqual(tools.dddf_pos.POS_NOUN, "n.")
    self.assertEqual(tools.dddf_pos.PARTS_OF_SPEECH[tools.dddf_pos.POS_NOUN], "noun")
    self.assertEqual(data_sources.oxford.vocabulary.POS_ABBREVIATIONS["n."], tools.dddf_pos.POS_NOUN)
    self.assertEqual(tools.merge_ecdict.POS_ABBREVIATIONS["n"], tools.dddf_pos.POS_NOUN)
    self.assertEqual(tools.merge_ecdict.POS_ABBREVIATIONS["num"], tools.dddf_pos.POS_NUMBER)

  def test_canonical_names_are_unique(self) -> None:
    names = list(tools.dddf_pos.PARTS_OF_SPEECH.values())

    self.assertEqual(len(names), len(set(names)))

  def test_source_mappings_only_target_canonical_abbreviations(self) -> None:
    for mapping in (data_sources.oxford.vocabulary.POS_ABBREVIATIONS, tools.merge_ecdict.POS_ABBREVIATIONS):
      for label, abbreviation in mapping.items():
        with self.subTest(label=label):
          self.assertIn(abbreviation, tools.dddf_pos.PARTS_OF_SPEECH)

  def test_sources_agree_on_number_and_exclamation(self) -> None:
    definitions = tools.merge_ecdict.parse_definitions("num. a quantity\ninterj. a greeting")

    self.assertEqual(definitions, [
        (data_sources.oxford.vocabulary.POS_NAMES["number"], "a quantity"),
        (data_sources.oxford.vocabulary.POS_NAMES["exclam."], "a greeting"),
    ])

  def test_source_aliases_share_canonical_names(self) -> None:
    definitions = tools.merge_ecdict.parse_definitions(
        "v. move\nvt. move\nvi. move\na. bright\nadj. bright\ns. bright\nr. swiftly\nadv. swiftly")

    self.assertEqual(definitions, [("verb", "move"), ("adjective", "bright"), ("adverb", "swiftly")])

  def test_oxford_preserves_specific_word_classes(self) -> None:
    for label in ("modal v.", "auxiliary v.", "phrasal v.", "linking v.", "indefinite article", "definite article",
                  "infinitive marker"):
      with self.subTest(label=label):
        abbreviation = data_sources.oxford.vocabulary.POS_ABBREVIATIONS[label]

        self.assertEqual(data_sources.oxford.vocabulary.POS_NAMES[label], tools.dddf_pos.PARTS_OF_SPEECH[abbreviation])


if __name__ == "__main__":
  unittest.main()
