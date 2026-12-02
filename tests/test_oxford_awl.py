"""Regression tests for saved Oxford Academic Word List pages."""

import datetime
import io
import json
import pathlib
import tempfile
import unittest
import unittest.mock

import yaml

import data_sources.oxford.awl
import data_sources.oxford.fetch
import data_sources.oxford.parser

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "oxford-awl.html"


class AcademicWordListTests(unittest.TestCase):

  def test_bound_forms_are_excluded_from_exports(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "2026-12-02.Oxford-AWL-sublist04-page01.html"
      path.write_text('''<ul class="wordlist-oxford3000">
<li><a href="/definition/american_english/dimensional">-dimensional</a></li>
<li><a href="/definition/american_english/dimension">dimension</a></li></ul>''',
                      encoding="utf-8")
      entries = data_sources.oxford.awl.parse_awl(path)

      self.assertEqual(entries[0]["headword"], "-dimensional")
      source = data_sources.oxford.parser.build_source(entries, "oxford-awl")
      data_sources.oxford.parser.write_results(path, entries)
      exported = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))

      self.assertEqual([entry["headword"] for entry in source["entries"]], ["dimension"])
      self.assertEqual([entry["headword"] for entry in exported], ["dimension"])

  def test_real_page_preserves_labels_sublist_and_export_membership(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "2026-12-02.Oxford-AWL-sublist01-page01.html"
      path.write_bytes(FIXTURE.read_bytes())
      entries = data_sources.oxford.awl.parse_awl(path)

      self.assertEqual(len(entries), 99)
      words = {entry["headword"] for entry in entries}

      self.assertTrue({"analyse", "analyze", "analytically", "ID"} <= words)
      self.assertTrue(all(entry.get("sublist") == 1 and entry["page"] == 1 for entry in entries))
      data_sources.oxford.parser.write_results(path, entries)
      document = yaml.safe_load(path.with_suffix(".yaml").read_text(encoding="utf-8"))

      for entry in document["entries"]:
        self.assertEqual(set(entry), {"headword", "source_ids", "vocabulary_lists"})
        self.assertEqual(entry["vocabulary_lists"], ["oxford-awl"])

      with unittest.mock.patch.object(data_sources.oxford.parser,
                                      "PATH_PDFS", pathlib.Path(directory)), unittest.mock.patch(
                                          "sys.argv", ["parser.py"]), unittest.mock.patch("sys.stdout",
                                                                                          new_callable=io.StringIO):
        self.assertEqual(data_sources.oxford.parser.main(), 0)

  def test_navigation_excludes_external_and_definition_links(self) -> None:
    page = data_sources.oxford.awl.read_page(FIXTURE.read_text(encoding="utf-8"))
    page.links.extend([
        "https://example.com/wordlist/american_english/academic/sublist02/",
        data_sources.oxford.awl.AWL_URL + "sublist11/", data_sources.oxford.awl.AWL_URL + "sublist02/?page=0"
    ])
    pages = data_sources.oxford.awl.navigation_pages(page)

    self.assertEqual({sublist for _, sublist, _ in pages}, set(range(1, 11)))
    self.assertIn((data_sources.oxford.awl.AWL_URL + "sublist01/?page=3", 1, 3), pages)
    self.assertTrue(all(url.startswith(data_sources.oxford.awl.AWL_URL) for url, _, _ in pages))

  def test_fetch_visits_pages_once_and_keeps_existing_file_on_invalid_html(self) -> None:
    text = FIXTURE.read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory() as directory:
      output = pathlib.Path(directory)
      links = [(data_sources.oxford.awl.AWL_URL + f"sublist{sublist:02}/", sublist, 1) for sublist in range(1, 11)]
      links.extend([(data_sources.oxford.awl.AWL_URL + "sublist01/?page=2", 1, 2)] * 2)

      with unittest.mock.patch.object(data_sources.oxford.fetch, "download_content",
                                      return_value=text.encode("utf-8")) as downloaded, unittest.mock.patch.object(
                                          data_sources.oxford.awl, "navigation_pages", return_value=links):
        data_sources.oxford.fetch.fetch_awl(output, datetime.date(2026, 12, 2))

      self.assertEqual(downloaded.call_count, 11)
      self.assertEqual(len(list(output.glob("*.html"))), 11)
      first = output / "2026-12-02.Oxford-AWL-sublist01-page01.html"
      before = first.read_bytes()

      with unittest.mock.patch.object(
          data_sources.oxford.fetch, "download_content",
          return_value=b"<html>Access denied</html>") as downloaded, unittest.mock.patch.object(data_sources.oxford.awl,
                                                                                                "navigation_pages",
                                                                                                return_value=links):
        data_sources.oxford.fetch.fetch_awl(output, datetime.date(2026, 12, 2))

      downloaded.assert_not_called()
      missing = output / "2026-12-02.Oxford-AWL-sublist10-page01.html"
      missing.unlink()

      with unittest.mock.patch.object(data_sources.oxford.fetch,
                                      "download_content",
                                      return_value=b"<html>Access denied</html>"), unittest.mock.patch.object(
                                          data_sources.oxford.awl, "navigation_pages", return_value=links):
        with self.assertRaisesRegex(ValueError, "No Academic Word List entries"):
          data_sources.oxford.fetch.fetch_awl(output, datetime.date(2026, 12, 2))

      self.assertEqual(first.read_bytes(), before)
      self.assertFalse(missing.exists())

  def test_rejects_empty_pages_and_invalid_filenames(self) -> None:
    with self.assertRaises(ValueError):
      data_sources.oxford.awl.read_page("<html><a href='/definition/american_english/apple'>apple</a></html>")

    for filename in ["unknown.html", "Oxford-AWL-sublist11-page01.html"]:
      with self.subTest(filename=filename), self.assertRaises(ValueError):
        data_sources.oxford.awl.parse_awl(pathlib.Path(filename))
