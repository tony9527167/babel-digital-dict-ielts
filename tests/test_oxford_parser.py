"""Regression coverage for Oxford HTML exports and CLI validation."""

import contextlib
import copy
import io
import json
import pathlib
import tempfile
import unittest
import unittest.mock

import yaml

import data_sources.oxford.parser
import data_sources.oxford.wordlist

HTML = '''<ul>
<li data-hw="test" data-ox3000="b2" data-ox5000="b2"><span class="pos">noun</span></li>
<li data-hw="test" data-ox3000="a1" data-ox5000="a1"><span class="pos">noun</span></li>
<li data-hw="test" data-ox5000="c1"><span class="pos">verb</span></li>
</ul>'''


class OxfordParserTests(unittest.TestCase):

  def test_exports_round_trip_without_mutating_records(self) -> None:
    records = data_sources.oxford.wordlist.read_page(HTML)
    original = copy.deepcopy(records)
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / 'oxford3000-5000.html'

      data_sources.oxford.parser.write_results(path, records)
      document = yaml.safe_load(path.with_suffix('.yaml').read_text())

      self.assertEqual(json.loads(path.with_suffix('.json').read_text()), original)
      self.assertEqual(records, original)
      self.assertEqual(document, data_sources.oxford.parser.build_source(records))
      self.assertEqual(document['entries'][0]['parts_of_speech'], [
          {
              'part_of_speech': 'noun',
              'cefr': 'A1'
          },
          {
              'part_of_speech': 'verb',
              'cefr': 'C1'
          },
      ])
      self.assertEqual(document['entries'][0]['source_ids'], ['oxford'])

  def test_default_cli_reads_html_assets(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / 'oxford3000-5000.html'
      path.write_text(HTML)

      with unittest.mock.patch.object(data_sources.oxford.parser, 'PATH_ASSETS', path.parent), unittest.mock.patch(
          'sys.argv', ['parser.py']), contextlib.redirect_stdout(io.StringIO()):
        self.assertEqual(data_sources.oxford.parser.main(), 0)

      self.assertTrue(path.with_suffix('.yaml').exists())
      self.assertTrue(path.with_suffix('.json').exists())

  def test_cli_rejects_non_html_input(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / 'unsupported.pdf'
      path.touch()
      errors = io.StringIO()

      with unittest.mock.patch('sys.argv', ['parser.py', str(path)]), contextlib.redirect_stderr(errors):
        with self.assertRaises(SystemExit) as raised:
          data_sources.oxford.parser.main()

      self.assertEqual(raised.exception.code, 1)
      self.assertIn('Input file must be Oxford vocabulary HTML', errors.getvalue())
      self.assertFalse(path.with_suffix('.yaml').exists())

  def test_empty_source(self) -> None:
    self.assertEqual(data_sources.oxford.parser.build_source([])['entries'], [])


if __name__ == '__main__':
  unittest.main()
