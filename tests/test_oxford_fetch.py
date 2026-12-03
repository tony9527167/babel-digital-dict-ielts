"""Tests for Oxford HTML downloads and snapshot validation."""

import io
import pathlib
import tempfile
import unittest
import unittest.mock

import data_sources.oxford.fetch


class FetchTests(unittest.TestCase):

  def test_cli_fetches_all_html_lists(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      output = pathlib.Path(directory)

      with unittest.mock.patch("sys.argv", ["fetch.py", "--output", str(output)]), unittest.mock.patch.object(
          data_sources.oxford.fetch, "fetch_wordlist") as wordlist, unittest.mock.patch.object(
              data_sources.oxford.fetch,
              "fetch_awl") as awl, unittest.mock.patch.object(data_sources.oxford.fetch, "fetch_topics") as topics:
        self.assertEqual(data_sources.oxford.fetch.main(), 0)

      self.assertEqual(wordlist.call_args_list, [
          unittest.mock.call(directory=output, filename="oxford3000-5000.html"),
          unittest.mock.call(directory=output, filename="opal.html"),
          unittest.mock.call(directory=output, filename="oxford-phrase-list.html"),
      ])
      awl.assert_called_once_with(directory=output)
      topics.assert_called_once_with(directory=output)

  def test_incomplete_download_is_rejected(self) -> None:
    response = io.BytesIO(b"<html>truncated")
    response.headers = {"Content-Length": "100"}

    with unittest.mock.patch.object(data_sources.oxford.fetch.urllib.request, "urlopen", return_value=response):
      with self.assertRaisesRegex(ValueError, "incomplete download"):
        data_sources.oxford.fetch.download_content("https://example.com/wordlist")

  def test_network_failure_preserves_existing_file(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      destination = pathlib.Path(directory) / "opal.html"
      destination.write_bytes(b"original")

      with unittest.mock.patch.object(data_sources.oxford.fetch.urllib.request,
                                      "urlopen",
                                      side_effect=data_sources.oxford.fetch.urllib.error.URLError("connection failed")):
        with self.assertRaises(data_sources.oxford.fetch.urllib.error.URLError):
          data_sources.oxford.fetch.download_content(data_sources.oxford.wordlist.HTML_LISTS["opal.html"])

      self.assertEqual(destination.read_bytes(), b"original")


if __name__ == "__main__":
  unittest.main()
