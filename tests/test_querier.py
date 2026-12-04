"""Coverage for dictionary query display."""

import contextlib
import io
import unittest

import tools.querier


class QuerierTests(unittest.TestCase):

  def test_entry_without_senses_displays_pos_and_cefr(self) -> None:
    entry = {"headword": "hand gel", "parts_of_speech": [{"part_of_speech": "noun", "cefr": "C2"}]}
    output = io.StringIO()

    with contextlib.redirect_stdout(output):
      tools.querier.print_entry(entry, detailed=True)

    self.assertEqual(output.getvalue(), "\nhand gel  |  C2\n  n.\n\n")

  def test_entry_displays_ipa_distinct_levels_and_definitions(self) -> None:
    entry = {
        "headword": "sample",
        "ipa": "/sample/",
        "parts_of_speech": [
            {"part_of_speech": "noun", "cefr": "A2", "senses": [{"definition": "a small amount"}]},
            {"part_of_speech": "verb", "cefr": "B2", "senses": []},
            {"part_of_speech": "adjective", "cefr": "A2"},
        ],
    }
    output = io.StringIO()

    with contextlib.redirect_stdout(output):
      tools.querier.print_entry(entry, detailed=True)

    self.assertEqual(output.getvalue(), "\nsample  |  /sample/  |  A2, B2\n  n. a small amount\n\n  v.\n\n  adj.\n\n")

  def test_prefix_displays_pos_without_senses(self) -> None:
    entry = {"headword": "hand gel", "parts_of_speech": [{"part_of_speech": "noun", "cefr": "C2"}]}
    output = io.StringIO()

    with contextlib.redirect_stdout(output):
      tools.querier.print_entry(entry, detailed=False)

    self.assertEqual(output.getvalue(), "\nhand gel\n  n.\n")
