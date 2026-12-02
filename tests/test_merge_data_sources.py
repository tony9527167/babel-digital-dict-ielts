"""Regression tests for DDDF source merging and YAML preservation."""
import copy
import pathlib
import subprocess
import sys
import tempfile
import unittest

from tools.merge_data_sources import load_sources, merge_documents, render, yaml_codec

HEADER = 'format: DDDF\nversion: 1\nlanguage: en\nentries:\n'


class MergeTests(unittest.TestCase):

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
      self.assertFalse(entries.exists())
      subprocess.run(command, capture_output=True, text=True, check=True)
      output = entries / "words.a.yaml"
      original = output.read_bytes()
      again = subprocess.run(command, capture_output=True, text=True, check=True)
      self.assertIn("Files updated: 0", again.stdout)
      self.assertEqual(output.read_bytes(), original)
      self.assertNotIn(b"\r", original)

  def test_merges_fields_entities_and_earliest_level(self) -> None:
    codec = yaml_codec()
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
    merge_documents(target, source, 'a')
    entry = target['entries'][0]
    self.assertEqual(entry['ipa'], 'sample')
    self.assertEqual(entry['topics'], ['Education'])
    self.assertEqual(entry['parts_of_speech'][0]['cefr'], 'B1')
    self.assertEqual(entry['parts_of_speech'][0]['senses'][0]['definition'], 'Existing definition.')
    self.assertEqual(len(entry['parts_of_speech']), 2)
    once = render(target)
    merge_documents(target, source, 'a')
    self.assertEqual(render(target), once)
    self.assertIn('ipa: "sample"', once)
    self.assertIn('part_of_speech: verb\n        cefr: B1', once)

  def test_preserves_comments_references_and_multiline_values(self) -> None:
    codec = yaml_codec()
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
    merge_documents(target, source, 'a')
    output = render(target)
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
      source = load_sources([pathlib.Path(directory)])
      self.assertEqual([entry['headword'] for entry in source['entries']], ['a', 'an'])
      self.assertEqual(source['sources'][0]['id'], 'source')


if __name__ == '__main__':
  unittest.main()
