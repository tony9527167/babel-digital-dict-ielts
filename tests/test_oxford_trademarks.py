"""Oxford trademark symbols do not become searchable word spelling."""

import json
import pathlib
import tempfile
import unittest

import yaml

import data_sources.oxford.awl
import data_sources.oxford.cefr
import data_sources.oxford.parser
import data_sources.oxford.topics


class TrademarkTests(unittest.TestCase):

  def test_cefr_removes_marks_without_changing_case_or_hyphens(self) -> None:
    for text, expected in [("zumba™ n.", "zumba"), ("Wi-Fi™ n.", "Wi-Fi"), ("Example® n.", "Example")]:
      with self.subTest(text=text):
        entry = data_sources.oxford.cefr.parse_entry(text, "B1", 1)

        self.assertEqual(entry["headword"], expected)

  def test_topic_and_academic_html_clean_the_parsed_headword(self) -> None:
    topic = data_sources.oxford.topics.read_page(
        '<h1>Exercise</h1><li id="l2:sport:exercise_zumba" data-hw="zumba™"><span class="pos">noun</span></li>',
        require_entries=True)
    academic = data_sources.oxford.awl.read_page(
        '<ul class="wordlist-oxford3000"><li><a href="/definition/american_english/wi-fi">Wi-Fi™</a></li></ul>')

    self.assertEqual(topic.entries[0]["headword"], "zumba")
    self.assertEqual(academic.headwords, ["Wi-Fi"])

  def test_json_and_yaml_exports_clean_cached_records_without_mutating_them(self) -> None:
    record = data_sources.oxford.cefr.parse_entry("Wi-Fi n.", "A2", 1)
    record["headword"] = "Wi-Fi™"
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "The_Oxford_3000_by_CEFR_level.pdf"

      data_sources.oxford.parser.write_results(path, [record])
      parsed = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
      document = yaml.safe_load(path.with_suffix(".yaml").read_text(encoding="utf-8"))

      self.assertEqual(parsed[0]["headword"], "Wi-Fi")
      self.assertEqual(document["entries"][0]["headword"], "Wi-Fi")
      self.assertEqual(record["headword"], "Wi-Fi™")


if __name__ == "__main__":
  unittest.main()
