"""Check tool imports, entry points, and repository-relative default paths."""

import pathlib
import subprocess
import sys
import tempfile
import unittest

from tools import merge_data_sources, check_oxford_coverage, count_entries, dddf_convert, querier

PATH_ROOT = pathlib.Path(__file__).resolve().parent.parent


class ToolPathTests(unittest.TestCase):

  def test_defaults_point_to_repository_data(self) -> None:
    self.assertEqual(merge_data_sources.PATH_ENTRIES, PATH_ROOT / "entries")
    self.assertEqual(merge_data_sources.PATH_SOURCES, PATH_ROOT / "data_sources")
    self.assertEqual(check_oxford_coverage.PATH_BASE, PATH_ROOT)
    self.assertEqual(count_entries.PATH_BASE, PATH_ROOT / "entries")
    self.assertEqual(pathlib.Path(dddf_convert.PATH_SOURCE_DEFAULT), PATH_ROOT / "entries")
    self.assertEqual(querier.PATH_DICTIONARY, PATH_ROOT / "build" / "ielts.dddc")

  def test_command_entry_points_from_another_directory(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      for module in (merge_data_sources, check_oxford_coverage, dddf_convert, querier):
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
