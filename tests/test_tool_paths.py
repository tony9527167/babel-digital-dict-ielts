"""Check tool imports, entry points, and repository-relative default paths."""

import pathlib
import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

import tools.merge_data_sources
import tools.check_oxford_coverage
import tools.analyse
import tools.dddf_convert
import tools.querier
import tools.query_wiktionary
import tools.check_wiktionary_coverage
import data_sources.oxford.fetch
import data_sources.oxford.parser
import data_sources.wiktionary.fetch
import data_sources.wiktionary.parser

PATH_ROOT = pathlib.Path(__file__).resolve().parent.parent


class ToolPathTests(unittest.TestCase):

  def test_querier_reports_missing_dictionary(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "missing.dddc"
      stderr = io.StringIO()
      with unittest.mock.patch.object(tools.querier, "PATH_DICTIONARY", path), \
          unittest.mock.patch.object(sys, "argv", ["querier.py", "example"]), \
          contextlib.redirect_stderr(stderr):
        result = tools.querier.main()

      self.assertEqual(result, 1)
      self.assertEqual(stderr.getvalue(), f"Error: Dictionary file not found: {path}\n")

  def test_defaults_point_to_repository_data(self) -> None:
    self.assertEqual(tools.merge_data_sources.PATH_ENTRIES, PATH_ROOT / "entries")
    self.assertEqual(tools.merge_data_sources.PATH_SOURCES, PATH_ROOT / "data_sources")
    self.assertEqual(tools.check_oxford_coverage.PATH_BASE, PATH_ROOT)
    self.assertEqual(tools.analyse.PATH_ENTRIES, PATH_ROOT / "entries")
    self.assertEqual(pathlib.Path(tools.dddf_convert.PATH_SOURCE_DEFAULT), PATH_ROOT / "entries")
    self.assertEqual(tools.querier.PATH_DICTIONARY, PATH_ROOT / "build" / "output.dddc")

  def test_command_entry_points_from_another_directory(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      for module in (tools.merge_data_sources, tools.check_oxford_coverage, tools.check_wiktionary_coverage,
                     tools.dddf_convert, tools.querier, tools.query_wiktionary, data_sources.oxford.fetch,
                     data_sources.oxford.parser, data_sources.wiktionary.fetch, data_sources.wiktionary.parser):
        with self.subTest(module=module.__name__):
          assert module.__file__ is not None
          result = subprocess.run(
              [sys.executable, str(pathlib.Path(module.__file__).resolve()), "--help"],
              cwd=directory,
              capture_output=True,
              text=True,
              check=False)

          self.assertEqual(result.returncode, 0, result.stderr)
          self.assertIn("usage:", result.stdout.lower())


if __name__ == "__main__":
  unittest.main()
