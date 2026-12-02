"""Tests for Oxford PDF downloads and existing-file replacement."""

import datetime
import io
import pathlib
import tempfile
import unittest
from unittest.mock import patch

from data_sources.oxford import fetch

PDF_CONTENT = b"%PDF-1.7\nexample content\n%%EOF\n"


class FetchTests(unittest.TestCase):

  def test_cli_fetches_all_pdf_and_awl_lists(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      output = pathlib.Path(directory)
      date = datetime.date(2026, 12, 2)
      with patch("sys.argv", ["fetch.py", "--output", str(output), "--date",
                              date.isoformat()]), patch.object(fetch,
                                                               "fetch_pdfs") as pdfs, patch.object(fetch,
                                                                                                   "fetch_awl") as awl:
        self.assertEqual(fetch.main(), 0)
      pdfs.assert_called_once_with(output, date)
      awl.assert_called_once_with(output, date)

  def response(self, content: bytes, length: int | None = None) -> io.BytesIO:
    response = io.BytesIO(content)
    response.headers = {"Content-Length": str(len(content) if length is None else length)}
    return response

  def test_fetches_all_seven_urls_with_existing_filename_pattern(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      output = pathlib.Path(directory)
      existing = output / "2026-12-02.OPAL_spoken-phrases.pdf"
      existing.write_bytes(b"previous PDF")
      with patch.object(fetch.urllib.request, "urlopen",
                        side_effect=lambda *args, **kwargs: self.response(PDF_CONTENT)) as opened:
        fetch.fetch_pdfs(output, datetime.date(2026, 12, 2))
      self.assertEqual(len(list(output.glob("*.pdf"))), 7)
      self.assertEqual(existing.read_bytes(), PDF_CONTENT)
      self.assertTrue((output / "2026-12-02.The_Oxford_3000_by_CEFR_level.pdf").exists())
      self.assertTrue((output / "2026-12-02.Oxford-Phrase-List.pdf").exists())
      self.assertEqual([call.args[0].full_url for call in opened.call_args_list],
                       [fetch.URL_BASE + path for path in fetch.PDF_PATHS])

  def test_invalid_or_incomplete_download_preserves_existing_file(self) -> None:
    for content, length in [(b"<html>Access denied</html>", None), (PDF_CONTENT, len(PDF_CONTENT) + 1)]:
      with self.subTest(content=content, length=length), tempfile.TemporaryDirectory() as directory:
        destination = pathlib.Path(directory) / "existing.pdf"
        destination.write_bytes(b"original")
        with patch.object(fetch.urllib.request, "urlopen", return_value=self.response(content, length)):
          with self.assertRaises(ValueError):
            fetch.download_pdf(fetch.URL_BASE + fetch.PDF_PATHS[0], destination)
        self.assertEqual(destination.read_bytes(), b"original")
        self.assertEqual(list(pathlib.Path(directory).iterdir()), [destination])

  def test_network_failure_preserves_existing_file(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      destination = pathlib.Path(directory) / "existing.pdf"
      destination.write_bytes(b"original")
      with patch.object(fetch.urllib.request, "urlopen", side_effect=fetch.urllib.error.URLError("connection failed")):
        with self.assertRaises(fetch.urllib.error.URLError):
          fetch.download_pdf(fetch.URL_BASE + fetch.PDF_PATHS[0], destination)
      self.assertEqual(destination.read_bytes(), b"original")


if __name__ == "__main__":
  unittest.main()
