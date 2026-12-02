"""Regression coverage for every Oxford PDF downloaded by fetch.py."""

import collections
import contextlib
import io
import pathlib
import tempfile
import unittest
import unittest.mock

import yaml

import data_sources.oxford.parser

PATH_SOURCES = pathlib.Path(__file__).resolve().parents[1] / "data_sources" / "oxford"
EXPECTED_ROWS = {
    "The_Oxford_3000_by_CEFR_level": 3313,
    "The_Oxford_5000_by_CEFR_level": 2012,
    "OPAL_spoken-single-words": 600,
    "OPAL_written-single-words": 1200,
    "OPAL_spoken-phrases": 249,
    "OPAL_written-phrases": 375,
    "Oxford-Phrase-List": 750,
}


class OxfordParserTests(unittest.TestCase):

  @classmethod
  def setUpClass(cls) -> None:
    cls.records = {}

    for stem in EXPECTED_ROWS:
      paths = sorted(PATH_SOURCES.glob(f"*.{stem}.pdf"))
      if not paths:
        raise AssertionError(f"Missing regression PDF: {stem}")

      cls.records[stem] = data_sources.oxford.parser.parse_pdf(paths[-1])

  def test_all_seven_pdfs_have_expected_counts_and_round_trip_dddf(self) -> None:
    for stem, expected in EXPECTED_ROWS.items():
      with self.subTest(source=stem):
        records = self.records[stem]

        self.assertEqual(len(records), expected)
        document = data_sources.oxford.parser.build_source(records)
        text = data_sources.oxford.parser.render_source(document)

        self.assertEqual(yaml.safe_load(text), document)
        self.assertNotIn("entries:\n\n", text)
        self.assertNotIn("parts_of_speech:\n\n", text)
        self.assertFalse(any("Oxford University Press" in entry["headword"] for entry in records))

  def test_all_exports_declare_and_resolve_oxford_provenance(self) -> None:
    for stem, records in self.records.items():
      with self.subTest(source=stem):
        document = data_sources.oxford.parser.build_source(records)

        self.assertEqual(document["sources"], [{
            "id": "oxford",
            "name": "Oxford Learner's Dictionary",
            "url": "https://www.oxfordlearnersdictionaries.com/wordlists/",
            "license": "Proprietary",
            "attribution": "(c) Oxford University Press"
        }])
        self.assertTrue(all(entry["source_ids"] == ["oxford"] for entry in document["entries"]))

        for entry in document["entries"]:
          self.assertNotIn("source", entry)

          for part in entry.get("parts_of_speech", []):
            for sense in part.get("senses", []):
              self.assertEqual(sense["source_ids"], ["oxford"])

        text = data_sources.oxford.parser.render_source(document)

        self.assertIn("\n\nsources:\n  - id: oxford", text)
        self.assertIn("\n\nentries:\n", text)
        document["sources"][0]["name"] = "Changed by caller"

        self.assertEqual(
            data_sources.oxford.parser.build_source(records)["sources"][0]["name"], "Oxford Learner's Dictionary")

  def test_academic_sublists_have_one_hundred_words_and_no_inferred_cefr(self) -> None:
    for mode, sublists in [("spoken", 6), ("written", 12)]:
      records = self.records[f"OPAL_{mode}-single-words"]
      self.assertEqual(collections.Counter(record["sublist"] for record in records),
                       {number: 100
                        for number in range(1, sublists + 1)})
      self.assertTrue(all(record["level"] is None for record in records))
      document = data_sources.oxford.parser.build_source(records)
      self.assertTrue(all("cefr" not in part for entry in document["entries"] for part in entry["parts_of_speech"]))

    spoken = {
        entry["headword"]: entry
        for entry in data_sources.oxford.parser.build_source(self.records["OPAL_spoken-single-words"])["entries"]
    }

    self.assertEqual(spoken["become"]["parts_of_speech"], [{"part_of_speech": "linking verb"}])
    self.assertEqual(spoken["less"]["parts_of_speech"], [{
        "part_of_speech": "determiner"
    }, {
        "part_of_speech": "pronoun"
    }, {
        "part_of_speech": "adverb"
    }])

  def test_phrase_groups_and_wrapped_headwords_are_preserved(self) -> None:
    spoken = self.records["OPAL_spoken-phrases"]
    written = self.records["OPAL_written-phrases"]

    self.assertEqual(len({entry["functional_area"] for entry in spoken}), 16)
    self.assertEqual(len({entry["functional_area"] for entry in written}), 15)
    self.assertIn("I want to talk about / look at / say", {entry["headword"] for entry in spoken})
    words = {entry["headword"]: entry for entry in written}

    self.assertIn("beyond the scope of (this book/article/chapter)", words)
    self.assertIn("the aim/purpose of this study/chapter/article", words)
    self.assertEqual(words["the extent of"]["functional_area"], "Expressing quantity/degree and increase/decrease")
    self.assertEqual(words["the extent of"]["page"], 3)

  def test_phrase_list_cefr_and_illustrations_stay_in_json_records(self) -> None:
    records = self.records["Oxford-Phrase-List"]

    self.assertEqual(collections.Counter(record["level"] for record in records), {
        "A1": 200,
        "A2": 175,
        "B1": 175,
        "B2": 125,
        "C1": 75
    })
    words = {entry["headword"]: entry for entry in records}

    self.assertEqual(words["kind of sb/sth"]["illustrations"], ["What kind of music do you like?"])
    self.assertEqual(words["important for sb/sth"]["illustrations"], ["It is important for sb/sth to do sth"])
    self.assertEqual(len(words["go off"]["illustrations"]), 4)

    for stem in ["Oxford-Phrase-List", "OPAL_spoken-phrases", "OPAL_written-phrases"]:
      identifier = data_sources.oxford.parser.vocabulary_list_for_path(pathlib.Path(stem + ".pdf"))

      for entry in data_sources.oxford.parser.build_source(self.records[stem], identifier)["entries"]:
        self.assertEqual(set(entry), {"headword", "source_ids", "vocabulary_lists"})
        self.assertEqual(entry["vocabulary_lists"], [identifier])

  def test_generated_phrase_headwords_have_no_editorial_markers(self) -> None:
    for stem in ["Oxford-Phrase-List", "OPAL_spoken-phrases", "OPAL_written-phrases"]:
      for entry in data_sources.oxford.parser.build_source(self.records[stem])["entries"]:
        self.assertNotRegex(entry["headword"], r"[()/…]|\.{3}|\b(?:sb|sth)\b")

    spoken = {
        entry["headword"]
        for entry in data_sources.oxford.parser.build_source(self.records["OPAL_spoken-phrases"])["entries"]
    }

    self.assertIn("I was going to", spoken)
    self.assertIn("we are going to", spoken)
    self.assertIn("I want to look at", spoken)
    self.assertIn("Are there any questions?", spoken)
    self.assertNotIn("Why do you think…?", spoken)

  def test_default_cli_processes_directory_and_writes_both_formats(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      output = pathlib.Path(directory)
      pdf = output / "2026-12-02.OPAL_spoken-phrases.pdf"
      pdf.touch()

      with unittest.mock.patch.object(data_sources.oxford.parser, "PATH_PDFS",
                                      output), unittest.mock.patch.object(
                                          data_sources.oxford.parser,
                                          "parse_pdf",
                                          return_value=self.records["OPAL_spoken-phrases"]), unittest.mock.patch(
                                              "sys.argv", ["parser.py"]), contextlib.redirect_stdout(io.StringIO()):
        self.assertEqual(data_sources.oxford.parser.main(), 0)

      self.assertTrue(pdf.with_suffix(".json").exists())
      self.assertEqual(yaml.safe_load(pdf.with_suffix(".yaml").read_text(encoding="utf-8")),
                       data_sources.oxford.parser.build_source(self.records["OPAL_spoken-phrases"], "oxford-opal"))

  def test_rejects_unsupported_pdf_names(self) -> None:
    with self.assertRaisesRegex(ValueError, "Unsupported Oxford PDF"):
      data_sources.oxford.parser.parse_pdf("unknown.pdf")


if __name__ == "__main__":
  unittest.main()
