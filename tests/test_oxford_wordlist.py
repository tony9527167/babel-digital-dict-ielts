"""Verify combined HTML parsing, list membership and download validation."""

import contextlib
import io
import json
import pathlib
import tempfile
import unittest
import unittest.mock

import data_sources.oxford.fetch
import data_sources.oxford.parser
import data_sources.oxford.wordlist

HTML = '''<ul>
<li data-hw="test" data-ox3000="a1" data-ox5000="a1"><span class="pos">noun</span></li>
<li data-hw="test" data-ox5000="b2"><span class="pos">verb</span></li>
<li data-hw="test" data-ox3000="a2" data-ox5000="a2"><span class="pos">noun</span></li>
<li data-hw="fifth" data-ox3000="a1" data-ox5000="a1"><span class="pos">ordinal number</span></li>
</ul>'''


class WordListTests(unittest.TestCase):

  def test_merges_memberships_and_earliest_level_per_part_of_speech(self) -> None:
    rows = data_sources.oxford.wordlist.read_page(HTML)

    source = data_sources.oxford.parser.build_source(rows)

    self.assertEqual(len(rows), 4)
    self.assertEqual(len(source["entries"]), 2)
    self.assertEqual(source["entries"][0]["vocabulary_lists"], ["oxford-3000", "oxford-5000"])
    self.assertEqual(source["entries"][0]["parts_of_speech"], [
        {
            "part_of_speech": "noun",
            "cefr": "A1"
        },
        {
            "part_of_speech": "verb",
            "cefr": "B2"
        },
    ])
    self.assertEqual(source["entries"][1]["parts_of_speech"][0]["part_of_speech"], "number")

  def test_mp3_urls_preserve_accents_and_export_without_leaking_between_rows(self) -> None:
    text = HTML.replace(
        '<span class="pos">noun</span>', '<span class="pos">noun</span>'
        '<div class="sound pron-uk" data-src-mp3="/media/uk.mp3" data-src-ogg="/wrong.ogg"></div>'
        '<div class="pron-us sound" data-src-mp3="https://audio.example/us.mp3"></div>', 1)

    rows = data_sources.oxford.wordlist.read_page(text)
    document = data_sources.oxford.parser.build_source(rows)

    self.assertEqual(rows[0]["uk_ipa_url"], "https://www.oxfordlearnersdictionaries.com/media/uk.mp3")
    self.assertEqual(rows[0]["us_ipa_url"], "https://audio.example/us.mp3")
    self.assertNotIn("uk_ipa_url", rows[1])
    self.assertNotIn("us_ipa_url", rows[1])
    self.assertEqual(document["entries"][0]["uk_ipa_url"], rows[0]["uk_ipa_url"])
    self.assertEqual(document["entries"][0]["us_ipa_url"], rows[0]["us_ipa_url"])
    self.assertNotIn("uk_ipa_url", document["entries"][1])

  def test_rejects_error_pages_and_malformed_rows(self) -> None:
    for text in [
        "<html>Access denied</html>",
        HTML.replace('data-ox5000="b2"', 'data-ox5000="invalid"'),
        HTML.replace('>verb<', '>unknown<'),
        HTML.replace('</li>', '', 1)[:120]
    ]:
      with self.subTest(text=text), self.assertRaises(ValueError):
        data_sources.oxford.wordlist.read_page(text)

  def test_download_validates_before_saving_and_skips_valid_snapshot(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      output = pathlib.Path(directory)
      destination = output / data_sources.oxford.wordlist.WORDLIST_FILENAME

      with unittest.mock.patch.object(data_sources.oxford.fetch, "download_content", return_value=b"Access denied"):
        with self.assertRaises(ValueError):
          data_sources.oxford.fetch.fetch_wordlist(output)

      self.assertFalse(destination.exists())

      with unittest.mock.patch.object(data_sources.oxford.fetch, "download_content",
                                      return_value=HTML.encode()) as download:
        data_sources.oxford.fetch.fetch_wordlist(output)
        data_sources.oxford.fetch.fetch_wordlist(output)

      download.assert_called_once_with(data_sources.oxford.wordlist.WORDLIST_URL)
      self.assertEqual(destination.read_text(), HTML)

  def test_opal_groups_and_phrases_preserve_membership(self) -> None:
    text = '<ul>' + ''.join([
        '<li data-hw="test" data-opal_spoken="sublist_1" data-opal_written="sublist_2">'
        '<span class="pos">noun</span></li>',
        '<li data-hw="I (just) want to" data-opal_spoken_phrases="focusing"></li>',
        '<li data-hw="in contrast" data-opal_written_phrases="expressing_contrasts"></li>',
    ]) + '</ul>'

    rows = data_sources.oxford.wordlist.read_page(text, "opal.html")
    document = data_sources.oxford.parser.build_source(rows)

    self.assertEqual(rows[0]["opal_lists"], {"spoken": "sublist_1", "written": "sublist_2"})
    self.assertIsNone(rows[0]["level"])
    self.assertEqual({entry["headword"]
                      for entry in document["entries"]}, {"test", "I want to", "I just want to", "in contrast"})
    self.assertTrue(all(entry["vocabulary_lists"] == ["oxford-opal"] for entry in document["entries"]))
    with self.assertRaisesRegex(ValueError, "Incomplete OPAL"):
      data_sources.oxford.wordlist.read_page(text.replace('data-opal_written="sublist_2"', ''), "opal.html")

  def test_phrase_list_cli_uses_html_and_ignores_old_pdf(self) -> None:
    text = '<ul><li data-hw="a bit" data-oxford_phrase_list="a2"></li></ul>'
    with tempfile.TemporaryDirectory() as directory:
      output = pathlib.Path(directory)
      path = output / "oxford-phrase-list.html"
      path.write_text(text)
      (output / "Oxford-Phrase-List.pdf").write_bytes(b"unused PDF")

      with unittest.mock.patch("sys.argv", ["parser.py", directory]), contextlib.redirect_stdout(io.StringIO()):
        self.assertEqual(data_sources.oxford.parser.main(), 0)

      self.assertFalse(path.with_suffix('.json').exists())

      with unittest.mock.patch("sys.argv",
                               ["parser.py", directory, "--phrase-list"]), contextlib.redirect_stdout(io.StringIO()):
        self.assertEqual(data_sources.oxford.parser.main(), 0)

      rows = json.loads(path.with_suffix('.json').read_text())
      self.assertEqual(rows[0]["level"], "A2")
      self.assertEqual(rows[0]["pos"], [])
      self.assertIn('oxford-phrase-list', path.with_suffix('.yaml').read_text())
      self.assertEqual(len(list(output.glob("*.json"))), 1)


if __name__ == "__main__":
  unittest.main()
