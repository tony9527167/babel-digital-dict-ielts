# cSpell:ignore Hokkien senseid wiktextract Malus domestica
"""Full English Wiktionary translation and compressed snapshot regression tests."""

import gzip
import io
import json
import pathlib
import tempfile
import unittest
import unittest.mock

import data_sources.metadata
import data_sources.wiktionary.fetch
import data_sources.wiktionary.parser
import data_sources.wiktionary.translations
import tools.merge_data_sources


class EnglishWiktionaryTests(unittest.TestCase):

  def test_chinese_forms_and_varieties(self):
    record = {
        "senses": [{
            "glosses": ["A fruit."],
            "translations": [{
                "code": "zh",
                "word": "蘋果 /苹果",
                "alt": "苹果"
            }, {
                "code": "cmn",
                "word": "果實"
            }, {
                "code": "zh",
                "word": "林檎",
                "tags": ["Hokkien"]
            }, {
                "code": "yue",
                "word": "蘋果"
            }, {
                "code": "ja",
                "word": "林檎"
            }, {
                "code": "zh",
                "note": "missing"
            }]
        }]
    }

    result = data_sources.wiktionary.translations.collect(record)

    self.assertEqual(result, [["蘋果", "苹果", "果實"]])

  def test_translation_alignment_and_ambiguity(self):
    record = {
        "word": "bank",
        "senses": [{
            "glosses": ["A financial institution."],
            "senseid": ["finance"]
        }, {
            "glosses": ["The land beside a river."]
        }],
        "translations": [{
            "code": "zh",
            "word": "銀行",
            "senseid": "finance"
        }, {
            "code": "zh",
            "word": "岸",
            "sense": "land beside a river"
        }, {
            "code": "zh",
            "word": "堤"
        }, {
            "code": "zh",
            "word": "庫",
            "sense": "storage"
        }]
    }

    result = data_sources.wiktionary.translations.collect(record)
    pending = data_sources.wiktionary.translations.unmatched(record)

    self.assertEqual(result, [["銀行"], ["岸"]])
    self.assertEqual([item["equivalents"] for item in pending], [["堤"], ["庫"]])

  def test_no_guess_for_shared_gloss_or_mismatched_single_sense(self):
    translation = {"code": "zh", "word": "岸", "sense": "river bank"}
    senses = [{"glosses": ["A river bank with trees."]}, {"glosses": ["A river bank of sand."]}]

    self.assertIsNone(data_sources.wiktionary.translations.matching_sense(translation, senses))
    self.assertIsNone(
        data_sources.wiktionary.translations.matching_sense(translation, [{
            "glosses": ["A financial institution."]
        }]))
    self.assertEqual(
        data_sources.wiktionary.translations.collect({
            "senses": [{
                "glosses": ["A fruit."]
            }],
            "translations": [{
                "code": "zh",
                "word": "果實"
            }]
        }), [["果實"]])

  def test_duplicate_senses_keep_all_equivalents(self):
    records = [{
        "pos": "noun",
        "senses": [{
            "glosses": ["A fruit."],
            "translations": [{
                "code": "zh",
                "word": word
            }]
        }]
    } for word in ("果實", "水果", "果实")]

    entry = data_sources.wiktionary.parser.convert("fruit", records, [], data_sources.metadata.SOURCE_ID_WIKTIONARY)

    self.assertEqual(entry["parts_of_speech"][0]["senses"][0]["translations"], {"zh-CN": "果實；水果；果实"})
    self.assertEqual(entry["source_ids"], ["wiktionary"])

  def test_gzip_export_metadata_review_and_repeat(self):
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      source = root / "raw-wiktextract-data.jsonl.gz"
      record = {
          "word": "fruit",
          "lang_code": "en",
          "pos": "noun",
          "senses": [{
              "glosses": ["A fruit."]
          }],
          "translations": [{
              "code": "zh",
              "word": "果實",
              "sense": "a fruit"
          }, {
              "code": "zh",
              "word": "結果",
              "sense": "result"
          }]
      }
      with gzip.open(source, "wt", encoding="utf-8") as output:
        output.write(json.dumps(record) + "\n")
      vocabulary = root / "vocabulary.yaml"
      vocabulary.write_text("format: DDDF\nversion: 1\nentries:\n  - headword: fruit\n", encoding="utf-8")
      destination = root / "export"

      report = data_sources.wiktionary.parser.parse(source, [str(vocabulary)], destination)
      exported = destination / "words.f.yaml"
      first = exported.read_bytes()
      document = tools.merge_data_sources.load_document(exported)
      data_sources.wiktionary.parser.parse(source, [str(vocabulary)], destination)

      self.assertEqual(report["translated_senses"], 1)
      self.assertEqual(report["unmatched_translations"], 1)
      self.assertEqual(document["sources"][0]["id"], "wiktionary")
      self.assertEqual(document["translations"], ["zh-CN"])
      self.assertEqual(
          json.loads((destination / "unmatched-translations.jsonl").read_text(encoding="utf-8"))["equivalents"], ["結果"])
      self.assertEqual(first, exported.read_bytes())

  def test_abbreviated_heading_matches_leaf_definition(self):
    translation = {"code": "zh", "word": "蘋果", "sense": "fruit of Malus domestica"}
    senses = [{
        "glosses": ["A round fruit.", "The fruit of the tree Malus domestica, cultivated for eating."]
    }, {
        "glosses": ["A round fruit.", "Something which resembles the fruit of Malus domestica."]
    }]

    self.assertEqual(data_sources.wiktionary.translations.matching_sense(translation, senses), 0)

    self.assertIsNone(data_sources.wiktionary.translations.matching_sense(translation, senses + senses))

  def test_compressed_download_validated_before_publication(self):
    content = gzip.compress(b'{"word":"cat","lang_code":"en"}\n')
    with tempfile.TemporaryDirectory() as directory:
      destination = pathlib.Path(directory) / "snapshot.jsonl.gz"
      response = io.BytesIO(content)
      response.headers = {"Content-Length": str(len(content))}
      with unittest.mock.patch("urllib.request.urlopen", return_value=response):
        downloaded = data_sources.wiktionary.fetch.download(destination, data_sources.wiktionary.fetch.URL_ENGLISH)

      self.assertTrue(downloaded)
      self.assertEqual(list(data_sources.wiktionary.fetch.records(destination))[0]["word"], "cat")

  def test_full_download_cli_uses_separate_directory(self):
    with unittest.mock.patch("sys.argv", ["fetch.py", "--edition", "full"]):
      with unittest.mock.patch("data_sources.wiktionary.fetch.download") as download:
        result = data_sources.wiktionary.fetch.main()

    self.assertEqual(result, 0)
    download.assert_called_once_with(data_sources.wiktionary.fetch.PATH_FULL_SOURCE,
                                     data_sources.wiktionary.fetch.URL_ENGLISH)

  def test_parser_cli_accepts_full_edition(self) -> None:
    arguments = ["parser.py", "--edition", "full", "--headwords-from", "entries/"]
    with unittest.mock.patch("sys.argv", arguments):
      with unittest.mock.patch("data_sources.wiktionary.parser.parse", return_value={}) as parse:
        result = data_sources.wiktionary.parser.main()

    self.assertEqual(result, 0)
    self.assertEqual(parse.call_args.kwargs, {"edition": "full"})

  def test_only_standard_written_chinese(self):
    accepted = [{
        "code": "zh",
        "lang": "Chinese",
        "word": "苹果"
    }, {
        "code": "cmn",
        "lang": "Mandarin Chinese",
        "word": "蘋果",
        "tags": ["Traditional-Chinese"]
    }, {
        "code": "zh",
        "word": "果實",
        "raw_tags": ["literary"]
    }]
    rejected = [{
        "code": "zh",
        "lang": "Chinese Cantonese",
        "word": "蘋果"
    }, {
        "code": "zh",
        "word": "蘋果",
        "raw_tags": ["Hokkien"]
    }, {
        "code": "zh",
        "word": "蘋果",
        "tags": ["dialectal"]
    }, {
        "code": "cmn",
        "word": "蘋果",
        "tags": ["colloquial"]
    }, {
        "code": "zh",
        "word": "蘋果",
        "tags": ["slang"]
    }, {
        "code": "zh",
        "word": "蘋果",
        "tags": ["unrecognised variety"]
    }]

    for translation in accepted:
      with self.subTest(translation=translation):
        self.assertEqual(data_sources.wiktionary.translations.equivalents(translation), [translation["word"]])
    for translation in rejected:
      with self.subTest(translation=translation):
        self.assertEqual(data_sources.wiktionary.translations.equivalents(translation), [])
