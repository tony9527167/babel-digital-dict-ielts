"""Regression tests for DDDF source merging and YAML preservation."""
import copy
import pathlib
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

import msgpack
import ruamel.yaml.comments

import tools.dddf_convert
import tools.merge_data_sources

HEADER = 'format: DDDF\nversion: 1\nlanguage: en\nentries:\n'


class MergeTests(unittest.TestCase):

  def test_headword_buckets_preserve_punctuation_accents_and_numbers(self) -> None:
    for headword, bucket in [("’cause", "c"), ("'cause", "c"), ("étude", "e"), ("émigré", "e"), ("-core", "c"),
                             ("18", "other"), ("apple", "a")]:
      with self.subTest(headword=headword):
        self.assertEqual(tools.merge_data_sources.headword_bucket(headword), bucket)

  def test_cli_merges_topic_headwords_with_non_ascii_initials(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      source = root / "source.yaml"
      source.write_text(HEADER + '''  - headword: ’cause
    topics: [Language]
  - headword: étude
    topics: [Music]
  - headword: émigré
    topics: [People]
  - headword: -core
    topics: [Language]
  - headword: '18'
    topics: [Film]
''',
                        encoding="utf-8")
      entries = root / "entries"
      script = pathlib.Path(__file__).resolve().parents[1] / "tools" / "merge_data_sources.py"
      command = [sys.executable, str(script), str(source), "--entries", str(entries)]

      subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=True)
      codec = tools.merge_data_sources.yaml_codec()
      groups = {path.stem: codec.load(path.read_text(encoding="utf-8"))["entries"] for path in entries.glob("*.yaml")}

      self.assertEqual({entry["headword"] for entry in groups["words.c"]}, {"’cause", "-core"})
      self.assertEqual({entry["headword"] for entry in groups["words.e"]}, {"étude", "émigré"})
      self.assertEqual(groups["words.other"], [{"headword": "18", "topics": ["Film"]}])
      encoded = tools.dddf_convert.encode_entries([entry for group in groups.values() for entry in group])
      self.assertEqual(len(encoded), 5)
      again = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=True)
      self.assertIn("Files updated: 0", again.stdout)

  def test_source_progress_is_flushed_before_loading(self) -> None:
    source = pathlib.Path("example.yaml")

    def fail_load(path: pathlib.Path) -> None:
      self.assertEqual(path, source)
      output.assert_any_call("Source [1/1] Loading example.yaml", file=sys.stderr, flush=True)
      raise ValueError("Stopped after progress output")

    with unittest.mock.patch("builtins.print") as output, unittest.mock.patch.object(tools.merge_data_sources,
                                                                                     "load_document",
                                                                                     side_effect=fail_load):
      with self.assertRaisesRegex(ValueError, "Stopped after progress output"):
        tools.merge_data_sources.load_sources([source])

  def test_inserts_missing_level_after_part_of_speech_in_yaml_mapping(self) -> None:
    target = tools.merge_data_sources.yaml_codec().load("part_of_speech: noun\nsenses: []\n")

    tools.merge_data_sources.merge_value(target, {"cefr": "A1"})

    self.assertEqual(list(target), ["part_of_speech", "cefr", "senses"])
    self.assertEqual(target["cefr"], "A1")

  def test_style_reorders_level_in_yaml_mapping(self) -> None:
    value = tools.merge_data_sources.yaml_codec().load("cefr: A1\npart_of_speech: noun\nsenses: []\n")

    tools.merge_data_sources.prepare_style(value)

    self.assertIsInstance(value, ruamel.yaml.comments.CommentedMap)
    self.assertEqual(list(value), ["part_of_speech", "cefr", "senses"])

  def test_merge_and_style_accept_plain_mappings(self) -> None:
    value = {"part_of_speech": "noun", "senses": []}

    tools.merge_data_sources.merge_value(value, {"cefr": "A1"})
    tools.merge_data_sources.prepare_style(value)

    self.assertEqual(value, {"part_of_speech": "noun", "senses": [], "cefr": "A1"})

  def test_vocabulary_lists_merge_as_unique_memberships_and_survive_encoding(self) -> None:
    codec = tools.merge_data_sources.yaml_codec()
    target = codec.load(HEADER + '''  - headword: apple
    vocabulary_lists: [ielts, oxford-3000]

  - headword: alternate
    ref: alternative
''')
    source = codec.load(HEADER + '''  - headword: apple
    source_ids: [oxford]
    vocabulary_lists: [oxford-3000, oxford-5000]

  - headword: as a result
    vocabulary_lists: [oxford-opal, oxford-phrase-list]

  - headword: alternate
    vocabulary_lists: [oxford-3000]
''')
    tools.merge_data_sources.merge_documents(target, source, 'a')
    entries = {entry['headword']: entry for entry in target['entries']}

    self.assertEqual(entries['apple']['vocabulary_lists'], ['ielts', 'oxford-3000', 'oxford-5000'])
    self.assertEqual(entries['apple']['source_ids'], ['oxford'])
    self.assertEqual(entries['alternate'], {'headword': 'alternate', 'ref': 'alternative'})
    self.assertNotIn('parts_of_speech', entries['as a result'])
    encoded = tools.dddf_convert.encode_entries([entries['apple'], entries['as a result']])

    self.assertEqual(msgpack.unpackb(encoded[0], raw=False)['vocabulary_lists'], entries['apple']['vocabulary_lists'])
    once = tools.merge_data_sources.render(target)
    tools.merge_data_sources.merge_documents(target, source, 'a')

    self.assertEqual(tools.merge_data_sources.render(target), once)

  def test_cli_pattern_updates_existing_and_creates_missing_letter(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      sources = root / "data_sources" / "oxford"
      sources.mkdir(parents=True)
      minimal_header = 'format: DDDF\nversion: 1\nentries:\n'
      (sources / "3000.yaml").write_text(minimal_header + '''  - headword: apple
    parts_of_speech:
      - part_of_speech: noun
        cefr: A1
''',
                                         encoding="utf-8")
      (sources / "5000.yaml").write_text(minimal_header + '''  - headword: apple
    parts_of_speech:
      - part_of_speech: noun
        cefr: B1

  - headword: by the way
''',
                                         encoding="utf-8")
      entries = root / "entries"
      entries.mkdir()
      existing = entries / "words.a.yaml"
      existing.write_text(HEADER + '  - headword: apple\n    ipa: "fruit"\n', encoding="utf-8")
      script = pathlib.Path(__file__).resolve().parents[1] / "tools" / "merge_data_sources.py"
      command = [sys.executable, str(script), str(sources / "*.yaml"), "--entries", str(entries)]
      before = existing.read_bytes()
      preview = subprocess.run(command + ["--dry-run"], capture_output=True, text=True, check=True)

      self.assertIn("Files to update: 1", preview.stdout)
      self.assertIn("words.a.yaml: processing took", preview.stderr)
      self.assertEqual(existing.read_bytes(), before)
      self.assertFalse((entries / "words.b.yaml").exists())
      words_only = subprocess.run(command, capture_output=True, text=True, check=True)

      self.assertIn("words.a.yaml: writing took", words_only.stderr)
      self.assertFalse((entries / "words.b.yaml").exists())
      command.append("--with-phrases")
      subprocess.run(command, capture_output=True, text=True, check=True)
      apple = tools.merge_data_sources.yaml_codec().load(existing.read_text(encoding="utf-8"))["entries"]

      self.assertEqual(len(apple), 1)
      self.assertEqual(apple[0]["ipa"], "fruit")
      self.assertEqual(apple[0]["parts_of_speech"][0]["cefr"], "A1")
      phrases = tools.merge_data_sources.yaml_codec().load(
          (entries / "words.b.yaml").read_text(encoding="utf-8"))["entries"]

      self.assertEqual(phrases, [{"headword": "by the way"}])
      again = subprocess.run(command, capture_output=True, text=True, check=True)

      self.assertIn("Files updated: 0", again.stdout)

  def test_default_filters_phrases_after_expanding_alternatives(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "source.yaml"
      path.write_text(HEADER + "  - headword: apple, as a result\n  - headword: well-being\n", encoding="utf-8")

      words = tools.merge_data_sources.load_sources([path])
      combined = tools.merge_data_sources.load_sources([path], with_phrases=True)

      self.assertEqual([entry["headword"] for entry in words["entries"]], ["apple", "well-being"])
      self.assertEqual([entry["headword"] for entry in combined["entries"]], ["apple", "as a result", "well-being"])

  def test_rejects_unmatched_source_pattern(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      with self.assertRaisesRegex(ValueError, "No DDDF YAML source files match"):
        tools.merge_data_sources.load_sources([pathlib.Path(directory) / "*.yaml"])

  def test_cli_dry_run_write_and_idempotence(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      source = root / "source.yaml"
      source.write_text(HEADER + "  - headword: apple\n    ipa: fruit\n", encoding="utf-8")
      entries = root / "entries"
      script = pathlib.Path(__file__).resolve().parents[1] / "tools" / "merge_data_sources.py"
      command = [sys.executable, str(script), str(source), "--entries", str(entries)]
      dry = subprocess.run(command + ["--dry-run"], capture_output=True, text=True, check=True)

      self.assertIn("Files to update: 1", dry.stdout)
      self.assertRegex(dry.stdout, r"Total elapsed time: \d+\.\d{3} seconds")
      self.assertIn("Per-file elapsed time (processing + writing):", dry.stdout)
      self.assertRegex(dry.stdout, r"words\.a\.yaml: \d+\.\d{3} seconds")
      self.assertIn("Source [1/1] Loading", dry.stderr)
      self.assertIn("Merging 1 source entries", dry.stderr)
      self.assertIn("Letter [1/1] Loading", dry.stderr)
      self.assertIn("Rendering updated YAML", dry.stderr)
      self.assertNotIn("Writing [", dry.stderr)
      self.assertFalse(entries.exists())
      written = subprocess.run(command, capture_output=True, text=True, check=True)

      self.assertIn("Writing [1/1]", written.stderr)
      self.assertRegex(written.stdout, r"Total elapsed time: \d+\.\d{3} seconds")
      output = entries / "words.a.yaml"
      original = output.read_bytes()
      again = subprocess.run(command, capture_output=True, text=True, check=True)

      self.assertIn("Files updated: 0", again.stdout)
      self.assertRegex(again.stdout, r"Total elapsed time: \d+\.\d{3} seconds")
      self.assertRegex(again.stdout, r"words\.a\.yaml: \d+\.\d{3} seconds")
      self.assertIn("Unchanged.", again.stderr)
      self.assertEqual(output.read_bytes(), original)
      self.assertNotIn(b"\r", original)

  def test_merges_fields_entities_and_earliest_level(self) -> None:
    codec = tools.merge_data_sources.yaml_codec()
    target = codec.load(HEADER + '''  - headword: access
    ipa: "sample"
    parts_of_speech:
      - part_of_speech: verb
        cefr: B2
        senses:
          - id: access.1
            definition: Existing definition.
''')
    source = codec.load(HEADER + '''  - headword: access
    ipa: replacement
    topics: [Education]
    parts_of_speech:
      - part_of_speech: verb
        cefr: B1
        senses:
          - id: access.1
            definition: Replacement definition.
            examples:
              - text: They access the files.

      - part_of_speech: noun
        cefr: A2
''')
    tools.merge_data_sources.merge_documents(target, source, 'a')
    entry = target['entries'][0]

    self.assertEqual(entry['ipa'], 'sample')
    self.assertEqual(entry['topics'], ['Education'])
    self.assertEqual(entry['parts_of_speech'][0]['cefr'], 'B1')
    self.assertEqual(entry['parts_of_speech'][0]['senses'][0]['definition'], 'Existing definition.')
    self.assertEqual(len(entry['parts_of_speech']), 2)
    once = tools.merge_data_sources.render(target)
    tools.merge_data_sources.merge_documents(target, source, 'a')

    self.assertEqual(tools.merge_data_sources.render(target), once)
    self.assertIn('ipa: "sample"', once)
    self.assertIn('part_of_speech: verb\n        cefr: B1', once)

  def test_scalar_list_items_stay_adjacent(self) -> None:
    text = HEADER + "  - headword: apple\n    vocabulary_lists:\n      - oxford-opal\n\n      - oxford-5000\n"
    codec = tools.merge_data_sources.yaml_codec()
    document = codec.load(text)

    rendered = tools.merge_data_sources.render(document)

    self.assertIn("vocabulary_lists:\n      - oxford-opal\n      - oxford-5000", rendered)
    self.assertEqual(codec.load(rendered), document)
    self.assertEqual(tools.merge_data_sources.render(codec.load(rendered)), rendered)

  def test_preserves_comments_references_and_multiline_values(self) -> None:
    codec = tools.merge_data_sources.yaml_codec()
    text = HEADER + '''  - headword: analyzer # spelling reference
    ref: analyser

  - headword: apple
    ipa: "fruit"
    note: |
      first paragraph

      second paragraph
'''
    target = codec.load(text)
    original = copy.deepcopy(target)
    source = codec.load(HEADER + '''  - headword: analyzer
    ipa: ignored

  - headword: apple
    topics: [Food]
''')
    tools.merge_data_sources.merge_documents(target, source, 'a')
    output = tools.merge_data_sources.render(target)

    self.assertEqual(target['entries'][0], original['entries'][0])
    self.assertIn('# spelling reference', output)
    self.assertEqual(codec.load(output)['entries'][1]['note'], original['entries'][1]['note'])
    self.assertIn('\n\n  - headword: apple', output)

  def test_loads_recursive_sources_splits_alternatives_and_merges_metadata(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / 'nested'
      path.mkdir()
      (path / 'source.yaml').write_text(
          HEADER.replace('entries:', 'sources:\n  - id: source\n    name: Example\nentries:') + '''  - headword: a, an
    parts_of_speech:
      - part_of_speech: indefinite article
        cefr: A1
''',
          encoding='utf-8')
      source = tools.merge_data_sources.load_sources([pathlib.Path(directory)])

      self.assertEqual([entry['headword'] for entry in source['entries']], ['a', 'an'])
      self.assertEqual(source['sources'][0]['id'], 'source')


if __name__ == '__main__':
  unittest.main()
