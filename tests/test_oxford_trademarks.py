"""Oxford trademark symbols do not become searchable word spelling."""

import json
import pathlib
import tempfile
import unittest

import yaml

import data_sources.oxford.awl
import data_sources.oxford.wordlist
import data_sources.oxford.parser
import data_sources.oxford.topics


class TrademarkTests(unittest.TestCase):

  def test_wordlist_export_removes_marks_without_changing_case_or_hyphens(self) -> None:
    for text, expected in [("zumba™", "zumba"), ("Wi-Fi™", "Wi-Fi"), ("Example®", "Example")]:
      with self.subTest(text=text):
        entries = data_sources.oxford.wordlist.read_page(
            f'<li data-hw="{text}" data-ox3000="b1" data-ox5000="b1"><span class="pos">noun</span></li>')
        document = data_sources.oxford.parser.build_source(entries)

        self.assertEqual(document["entries"][0]["headword"], expected)

  def test_topic_and_academic_html_clean_the_parsed_headword(self) -> None:
    topic = data_sources.oxford.topics.read_page(
        '<h1>Exercise</h1><li id="l2:sport:exercise_zumba" data-hw="zumba™"><span class="pos">noun</span></li>',
        require_entries=True)
    academic = data_sources.oxford.awl.read_page(
        '<ul class="wordlist-oxford3000"><li><a href="/definition/american_english/wi-fi">Wi-Fi™</a></li></ul>')

    self.assertEqual(topic.entries[0]["headword"], "zumba")
    self.assertEqual(academic.headwords, ["Wi-Fi"])

  def test_json_and_yaml_exports_clean_cached_records_without_mutating_them(self) -> None:
    record = data_sources.oxford.wordlist.read_page(
        '<li data-hw="Wi-Fi" data-ox3000="a2" data-ox5000="a2"><span class="pos">noun</span></li>')[0]
    record["headword"] = "Wi-Fi™"
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "oxford3000-5000.html"

      data_sources.oxford.parser.write_results(path, [record])
      parsed = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
      document = yaml.safe_load(path.with_suffix(".yaml").read_text(encoding="utf-8"))

      self.assertEqual(parsed[0]["headword"], "Wi-Fi")
      self.assertEqual(document["entries"][0]["headword"], "Wi-Fi")
      self.assertEqual(record["headword"], "Wi-Fi™")


if __name__ == "__main__":
  unittest.main()
