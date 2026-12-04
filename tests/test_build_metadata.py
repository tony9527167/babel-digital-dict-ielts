"""Build timestamps and dictionary information remain compatible across builds."""

import contextlib
import io
import pathlib
import sys
import tempfile
import unittest
import unittest.mock

import msgpack

import tools.dddf_convert
import tools.querier


class BuildMetadataTests(unittest.TestCase):

  def test_default_timestamp_uses_current_unix_seconds(self) -> None:
    with unittest.mock.patch.object(tools.dddf_convert.time, "time", return_value=1800000000.75):
      metadata = tools.dddf_convert.encode_metadata([])

    self.assertEqual(msgpack.unpackb(metadata, raw=False), {"built_at": 1800000000, "docs": []})

  def test_fixed_timestamp_produces_identical_compact_files(self) -> None:
    with unittest.mock.patch.object(sys, "argv", ["dddf_convert.py", "--built-at", "0"]):
      arguments = tools.dddf_convert.parse_arguments()

    first = tools.dddf_convert.build_compact(tools.dddf_convert.encode_metadata([], arguments.built_at), [], [])
    second = tools.dddf_convert.build_compact(tools.dddf_convert.encode_metadata([], arguments.built_at), [], [])

    self.assertEqual(first, second)
    self.assertEqual(arguments.built_at, 0)

  def test_info_reads_new_and_legacy_metadata_without_a_query(self) -> None:
    for metadata, expected in (({"built_at": 0, "docs": []}, "1970-01-01 00:00 UTC"), ({"docs": []}, "unknown")):
      with self.subTest(metadata=metadata), tempfile.TemporaryDirectory() as directory:
        path = pathlib.Path(directory) / "dictionary.dddc"
        encoded = tools.dddf_convert.encode_entries([{"headword": "whim"}])
        path.write_bytes(tools.dddf_convert.build_compact(msgpack.packb(metadata), [(b"whim", 0)], encoded))
        output = io.StringIO()

        with unittest.mock.patch.object(tools.querier, "PATH_DICTIONARY", path), \
            unittest.mock.patch.object(sys, "argv", ["querier.py", "--info"]), \
            contextlib.redirect_stdout(output):
          result = tools.querier.main()

        self.assertEqual(result, 0)
        self.assertEqual(output.getvalue(), f"Dictionary: {path}\nEntries: 1\nBuilt at: {expected}\nSize: 0.00 MB\n")
        dictionary = tools.querier.load_dictionary(path)
        self.assertEqual(tools.querier.find_matches(dictionary, "whim"), ([0], True))
