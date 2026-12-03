"""Keep reference samples out of automatic dictionary imports."""

import pathlib
import tempfile
import unittest
import unittest.mock

import tools.merge_data_sources

HEADER = "format: DDDF\nversion: 1\nlanguage: en\nentries:\n"


class SourceSampleTests(unittest.TestCase):

  def test_directory_import_skips_samples_but_explicit_file_can_be_reviewed(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      root = pathlib.Path(directory)
      samples = root / "chatgpt"
      samples.mkdir()
      sample = samples / "sample.yaml"
      sample.write_text(HEADER + "  - headword: sample\n", encoding="utf-8")
      (root / "vocabulary.yaml").write_text(HEADER + "  - headword: vocabulary\n", encoding="utf-8")

      with unittest.mock.patch.object(tools.merge_data_sources, "PATH_SAMPLES", samples):
        automatic = tools.merge_data_sources.load_sources([root])
        explicit = tools.merge_data_sources.load_sources([sample])

      self.assertEqual([entry["headword"] for entry in automatic["entries"]], ["vocabulary"])
      self.assertEqual([entry["headword"] for entry in explicit["entries"]], ["sample"])

  def test_sample_directory_alone_has_no_importable_sources(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      samples = pathlib.Path(directory)
      (samples / "sample.yaml").write_text(HEADER + "  - headword: sample\n", encoding="utf-8")

      with unittest.mock.patch.object(tools.merge_data_sources, "PATH_SAMPLES", samples):
        with self.assertRaisesRegex(ValueError, "No DDDF YAML source files found"):
          tools.merge_data_sources.load_sources([samples])


if __name__ == "__main__":
  unittest.main()
