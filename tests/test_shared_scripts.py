"""Integration coverage for shared snapshot, vocabulary and binary helpers."""

import io
import pathlib
import tempfile
import unittest
import unittest.mock

import data_sources.downloads
import data_sources.oxford.fetch
import data_sources.wiktionary.fetch
import tools.check_wiktionary_coverage
import tools.dddf_convert
import tools.querier
import tools.query_wiktionary


class SharedScriptTests(unittest.TestCase):

  def test_compact_writer_reader_preserve_references_and_inflections(self) -> None:
    documents = [{
        "entries": [
            {
                "headword": "colour",
                "word_forms": [{
                    "form": "colours"
                }]
            },
            {
                "headword": "color",
                "ref": "colour"
            },
            {
                "headword": "colourful"
            },
        ]
    }]
    entries, identifiers = tools.dddf_convert.collect_entries(documents)
    search = tools.dddf_convert.build_search_idx(entries, identifiers)
    encoded = tools.dddf_convert.encode_entries(entries)

    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "dictionary.dddc"
      path.write_bytes(tools.dddf_convert.build_compact(tools.dddf_convert.encode_metadata(documents), search, encoded))
      dictionary = tools.querier.load_dictionary(path)
      reference, exact_reference = tools.querier.find_matches(dictionary, "COLOR")
      inflection, exact_inflection = tools.querier.find_matches(dictionary, "colours")
      prefix, exact_prefix = tools.querier.find_matches(dictionary, "col")

      self.assertEqual(reference, inflection)
      self.assertEqual(dictionary.entry(reference[0]), entries[0])
      self.assertTrue(exact_reference)
      self.assertTrue(exact_inflection)
      self.assertFalse(exact_prefix)
      self.assertEqual(len(prefix), 2)

  def test_failed_snapshot_keeps_existing_data_and_removes_temporary_file(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      destination = pathlib.Path(directory) / "snapshot"
      destination.write_bytes(b"original")

      with self.assertRaisesRegex(ValueError, "invalid snapshot"):
        with data_sources.downloads.snapshot(destination) as temporary_path:
          temporary_path.write_bytes(b"invalid")
          raise ValueError("invalid snapshot")

      self.assertEqual(destination.read_bytes(), b"original")
      self.assertEqual(list(destination.parent.iterdir()), [destination])

  def test_both_downloaders_reject_incomplete_transfer_without_publishing(self) -> None:
    for download in (data_sources.oxford.fetch.download_content, data_sources.wiktionary.fetch.download):
      with self.subTest(download=download.__module__), tempfile.TemporaryDirectory() as directory:
        destination = pathlib.Path(directory) / "snapshot"
        response = io.BytesIO(b'{"word":"cat"}\n')
        response.headers = {"Content-Length": "999"}

        with unittest.mock.patch("urllib.request.urlopen", return_value=response):
          with self.assertRaisesRegex(ValueError, "incomplete download"):
            download(destination if download is data_sources.wiktionary.fetch.download else "https://example.com")

        self.assertEqual(list(destination.parent.iterdir()), [])

  def test_coverage_skips_non_english_records_and_reports_bad_line(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "snapshot.jsonl"
      path.write_text('\n{"lang_code":"fr"}\n{"word":" Cat ","lang_code":"en"}\n', encoding="utf-8")

      found = tools.check_wiktionary_coverage.find_covered_headwords(path, {"cat", "dog"})

      self.assertEqual(found, {"cat"})
      path.write_text('{"word":"cat"}\n[]\n', encoding="utf-8")
      with self.assertRaisesRegex(ValueError, r"snapshot.jsonl:2:"):
        tools.check_wiktionary_coverage.find_covered_headwords(path, {"cat"})

  def test_query_uses_same_gloss_cleanup_as_import(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "snapshot.jsonl"
      path.write_text('{"word":"cat","lang_code":"en","pos":"noun","senses":[{"glosses":[null," A cat. ",""]}]}\n',
                      encoding="utf-8")

      entries, exact = tools.query_wiktionary.find_matches(path, "cat")

      self.assertTrue(exact)
      self.assertEqual(entries[0]["parts_of_speech"][0]["senses"][0]["definition"], "A cat.")


if __name__ == "__main__":
  unittest.main()
