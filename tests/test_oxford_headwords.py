"""Test expansion of source notation without removing linguistic punctuation."""

import copy
import unittest

import data_sources.oxford.headwords
import data_sources.oxford.parser


class HeadwordTests(unittest.TestCase):

  def test_expands_complete_and_shared_phrase_alternatives(self) -> None:
    cases = {
        "I was going to / we are going to": ["I was going to", "we are going to"],
        "I want to talk about / look at / say": ["I want to talk about", "I want to look at", "I want to say"],
        "in/within the context of": ["in the context of", "within the context of"],
        "it is important to recognize/be aware of/bear in mind":
        ["it is important to recognize", "it is important to be aware of", "it is important to bear in mind"],
    }

    for source, expected in cases.items():
      with self.subTest(source=source):
        self.assertEqual(data_sources.oxford.headwords.expand_phrase_headwords(source), expected)

  def test_expands_optional_words_suffixes_and_combined_choices(self) -> None:
    self.assertEqual(data_sources.oxford.headwords.expand_phrase_headwords("I (just) want to"),
                     ["I want to", "I just want to"])
    self.assertEqual(set(data_sources.oxford.headwords.expand_phrase_headwords("(the) way(s) in which")),
                     {"way in which", "ways in which", "the way in which", "the ways in which"})
    self.assertEqual(
        set(data_sources.oxford.headwords.expand_phrase_headwords("(to/should/need to) be taken into account")), {
            "be taken into account", "to be taken into account", "should be taken into account",
            "need to be taken into account"
        })
    self.assertEqual(set(data_sources.oxford.headwords.expand_phrase_headwords("the/an effect(s) on")),
                     {"the effect on", "the effects on", "an effect on"})

  def test_keeps_linguistic_punctuation(self) -> None:
    for headword in ["How are you?", "don't", "well-being", "No problem!", "café"]:
      self.assertEqual(data_sources.oxford.headwords.expand_phrase_headwords(headword), [headword])

  def test_keeps_templates_and_unresolved_choices_out_of_dddf(self) -> None:
    for headword in ["How about…?", "How about...?", "look at sb/sth", "from (unfinished", "take a turn / give way"]:
      self.assertEqual(data_sources.oxford.headwords.expand_phrase_headwords(headword), [])

  def test_deduplicates_expansions_without_mutating_json_records(self) -> None:
    entries = [{
        "headword": label,
        "level": None,
        "pos": [],
        "homograph": None,
        "gloss": None,
        "page": 1
    } for label in ["I (just) want to", "I want to", "How about…?", "How are you?"]]
    original = copy.deepcopy(entries)
    document = data_sources.oxford.parser.build_source(entries)

    self.assertEqual(document["entries"], [{
        "headword": "I want to",
        "source_ids": ["oxford"]
    }, {
        "headword": "I just want to",
        "source_ids": ["oxford"]
    }, {
        "headword": "How are you?",
        "source_ids": ["oxford"]
    }])
    self.assertEqual(entries, original)


if __name__ == "__main__":
  unittest.main()
