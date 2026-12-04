# cspell:ignore wiktextract
"""Tests for Simple English Wiktionary download and conversion."""

import io
import json
import pathlib
import tempfile
import unittest
import unittest.mock

import data_sources.wiktionary.fetch
import data_sources.wiktionary.parser
import tools.dddf_pos
import tools.merge_data_sources


class WiktionaryTests(unittest.TestCase):

  def test_conversion_and_repeat(self):
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      vocabulary = root / "vocabulary.yaml"
      vocabulary.write_text(
          "format: DDDF\nversion: 1\nlanguage: en\nentries:\n  - headword: cat\n  - headword: Cat\n  - headword: missing\n  - headword: cats\n    ref: cat\n",
          encoding="utf-8")
      source = root / "snapshot.jsonl"
      records = [
          {
              "word": "",
              "lang_code": "fr",
              "pos": "noun"
          },
          {
              "title": "cats",
              "redirect": "cat",
              "pos": "hard-redirect"
          },
          {
              "word": "cat",
              "lang_code": "en",
              "pos": "noun",
              "senses": [{
                  "glosses": ["A small animal."],
                  "examples": [{
                      "text": "The cat sleeps."
                  }]
              }, {
                  "glosses": ["Another meaning."]
              }],
              "sounds": [{
                  "ipa": "/kat/",
                  "tags": ["US"]
              }]
          },
          {
              "word": "cat",
              "lang_code": "en",
              "pos": "verb",
              "senses": [{
                  "glosses": ["To raise an anchor."]
              }]
          },
          {
              "word": "cat",
              "lang_code": "fr",
              "pos": "noun",
              "senses": [{
                  "glosses": ["Wrong language."]
              }]
          },
          {
              "word": "other",
              "lang_code": "en",
              "pos": "noun",
              "senses": []
          },
      ]
      source.write_text("\n".join(json.dumps(record) for record in records), encoding="utf-8")
      output = root / "output"

      report = data_sources.wiktionary.parser.parse(source, [str(vocabulary)], output)
      exported = output / "words.c.yaml"
      first = exported.read_bytes()
      document = tools.merge_data_sources.load_document(exported)
      data_sources.wiktionary.parser.parse(source, [str(vocabulary)], output)

      self.assertEqual(report["found"], 1)
      self.assertEqual(report["missing"], ["Cat", "cats", "missing"])
      self.assertEqual(report["incomplete"], ["cat"])
      self.assertEqual(first, exported.read_bytes())
      entry = document["entries"][0]
      self.assertNotIn("ipa", entry)
      self.assertEqual(len(entry["parts_of_speech"]), 2)
      self.assertEqual(entry["parts_of_speech"][1]["senses"][0]["id"], "cat.3")

  def test_examples_keep_first_two_after_duplicate_senses_merge(self):
    records = [{
        "pos": "noun",
        "senses": [{
            "glosses": ["A small animal."],
            "examples": [{
                "text": " "
            }, {
                "text": " The cat sleeps. "
            }, {
                "text": None
            }]
        }, {
            "glosses": ["Another meaning."],
            "examples": [{
                "text": "One example."
            }, {
                "text": "Second example."
            }, {
                "text": "Third example."
            }]
        }]
    }, {
        "pos": "noun",
        "senses": [{
            "glosses": ["A small animal."],
            "examples": [{
                "text": "The cat eats."
            }, {
                "text": "The cat plays."
            }]
        }]
    }]

    entry = data_sources.wiktionary.parser.convert("cat", records, [])

    senses = entry["parts_of_speech"][0]["senses"]
    self.assertEqual(senses[0]["examples"], [{"text": "The cat sleeps."}, {"text": "The cat eats."}])
    self.assertEqual(senses[1]["examples"], [{"text": "One example."}, {"text": "Second example."}])

  def test_existing_sense_ids_do_not_collide(self):
    existing = [{
        "parts_of_speech": [{
            "part_of_speech": "noun",
            "senses": [{
                "id": "cat.1",
                "definition": "Existing meaning."
            }]
        }]
    }]
    records = [{"pos": "noun", "senses": [{"glosses": ["New meaning."]}]}]

    entry = data_sources.wiktionary.parser.convert("cat", records, existing)

    self.assertEqual(entry["parts_of_speech"][0]["senses"][0]["id"], "cat.2")

  def test_download_validation_and_skip(self):
    content = b'{"word":"cat","lang_code":"en"}\n'
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "snapshot.jsonl"
      response = io.BytesIO(content)
      response.headers = {"Content-Length": str(len(content))}
      with unittest.mock.patch("urllib.request.urlopen", return_value=response) as request:
        self.assertTrue(data_sources.wiktionary.fetch.download(path))
        self.assertFalse(data_sources.wiktionary.fetch.download(path))

      self.assertEqual(path.read_bytes(), content)
      request.assert_called_once()

  def test_invalid_download_leaves_no_snapshot(self):
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "snapshot.jsonl"
      response = io.BytesIO(b"<html>error</html>")
      response.headers = {}
      with unittest.mock.patch("urllib.request.urlopen", return_value=response):
        with self.assertRaises(ValueError):
          data_sources.wiktionary.fetch.download(path)

      self.assertEqual(list(path.parent.iterdir()), [])

  def test_reference_entry_is_not_expanded(self):
    records = [{"pos": "noun", "senses": [{"glosses": ["A colour."]}]}]

    entry = data_sources.wiktionary.parser.convert("color", records, [{"headword": "color", "ref": "colour"}])

    self.assertNotIn("parts_of_speech", entry)

  def test_incomplete_transfer_is_rejected(self):
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "snapshot.jsonl"
      response = io.BytesIO(b'{"word":"cat"}\n')
      response.headers = {"Content-Length": "999"}
      with unittest.mock.patch("urllib.request.urlopen", return_value=response):
        with self.assertRaisesRegex(ValueError, "incomplete download"):
          data_sources.wiktionary.fetch.download(path)

      self.assertFalse(path.exists())

  def test_download_filename_has_no_date_prefix(self):
    with unittest.mock.patch("sys.argv", ["fetch.py", "--output", "assets"]):
      with unittest.mock.patch("data_sources.wiktionary.fetch.download") as download:
        result = data_sources.wiktionary.fetch.main()

    self.assertEqual(result, 0)
    download.assert_called_once_with(pathlib.Path("assets/simple-extract.jsonl"))

  def test_parts_of_speech_use_canonical_names(self):
    for label, abbreviation in data_sources.wiktionary.parser.POS_ABBREVIATIONS.items():
      with self.subTest(label=label):
        records = [{"pos": label, "senses": [{"glosses": ["A meaning."]}]}]

        entry = data_sources.wiktionary.parser.convert("example", records, [])

        self.assertEqual(entry["parts_of_speech"][0]["part_of_speech"], tools.dddf_pos.PARTS_OF_SPEECH[abbreviation])

  def test_parser_default_source(self):
    expected = pathlib.Path(__file__).resolve().parents[1] / "data_sources/wiktionary/assets/simple-extract.jsonl"
    with unittest.mock.patch("sys.argv", ["parser.py", "--headwords-from", "entries/"]):
      with unittest.mock.patch("data_sources.wiktionary.parser.parse", return_value={}) as parse:
        result = data_sources.wiktionary.parser.main()

    self.assertEqual(result, 0)
    parse.assert_called_once_with(expected, ["entries/"], expected.parent)

  def test_parser_output_directory_with_external_source(self):
    source = pathlib.Path("downloads/raw-wiktextract-data.jsonl")
    default_output = pathlib.Path(__file__).resolve().parents[1] / "data_sources/wiktionary/assets"
    for output in (None, pathlib.Path("custom-output")):
      with self.subTest(output=output):
        arguments = ["parser.py", "--source", str(source), "--headwords-from", "entries/"]
        if output is not None:
          arguments.extend(["--output", str(output)])

        with unittest.mock.patch("sys.argv", arguments):
          with unittest.mock.patch("data_sources.wiktionary.parser.parse", return_value={}) as parse:
            result = data_sources.wiktionary.parser.main()

        self.assertEqual(result, 0)
        parse.assert_called_once_with(source, ["entries/"], output or default_output)

  def test_parser_prints_only_brief_statistics(self):
    report = {"requested": 3, "found": 2, "exported": 2, "missing": ["missing-word"], "incomplete": ["unfinished-word"]}
    output = io.StringIO()
    with unittest.mock.patch("sys.argv", ["parser.py", "--headwords-from", "entries/"]):
      with unittest.mock.patch("data_sources.wiktionary.parser.parse", return_value=report):
        with unittest.mock.patch("sys.stdout", output):
          result = data_sources.wiktionary.parser.main()

    self.assertEqual(result, 0)
    self.assertEqual(output.getvalue(), "requested: 3\nfound: 2\nexported: 2\nmissing: 1\nincomplete: 1\n")

  def test_unmatched_inputs_fail(self):
    with self.assertRaises(ValueError):
      data_sources.wiktionary.parser.load_vocabulary(["no-such-vocabulary-*.yaml"])

  def test_english_only_records_still_validate_english_words(self):
    for word in (None, "", 123):
      with self.subTest(word=word), tempfile.TemporaryDirectory() as directory:
        source = pathlib.Path(directory) / "snapshot.jsonl"
        source.write_text(json.dumps({"word": word, "lang_code": "en"}), encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "snapshot.jsonl:1: expected a non-empty word"):
          list(data_sources.wiktionary.fetch.records(source, english_only=True))

  def test_records_skip_whitespace_entries_and_continue(self):
    records = [{
        "word": word,
        "lang_code": language,
        "pos": "verb",
        "original_title": "Unsupported titles/Space"
    } for language in ("mul", "en") for word in (" ", "\t", "\u202f")]
    expected = {"word": "cat", "lang_code": "en", "pos": "noun"}
    records.append(expected)
    with tempfile.TemporaryDirectory() as directory:
      source = pathlib.Path(directory) / "snapshot.jsonl"
      source.write_text("\n".join(json.dumps(record) for record in records), encoding="utf-8")

      for english_only in (False, True):
        with self.subTest(english_only=english_only):
          result = list(data_sources.wiktionary.fetch.records(source, english_only=english_only))

          self.assertEqual(result, [expected])


if __name__ == "__main__":
  unittest.main()
