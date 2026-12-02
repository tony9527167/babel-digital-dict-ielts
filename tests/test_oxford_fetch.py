"""Tests for Oxford PDF downloads and existing-file replacement."""

import datetime
import io
import pathlib
import tempfile
import unittest
import unittest.mock

import data_sources.oxford.fetch

PDF_CONTENT = b"%PDF-1.7\nexample content\n%%EOF\n"


class FetchTests(unittest.TestCase):

  def test_cli_fetches_all_pdf_and_awl_lists(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      output = pathlib.Path(directory)
      date = datetime.date(2026, 12, 2)

      with unittest.mock.patch("sys.argv",
                               ["fetch.py", "--output", str(output), "--date",
                                date.isoformat()]), unittest.mock.patch.object(
                                    data_sources.oxford.fetch, "fetch_pdfs") as pdfs, unittest.mock.patch.object(
                                        data_sources.oxford.fetch, "fetch_awl") as awl, unittest.mock.patch.object(
                                            data_sources.oxford.fetch, "fetch_topics") as topics:
        self.assertEqual(data_sources.oxford.fetch.main(), 0)

      pdfs.assert_called_once_with(output, date)
      awl.assert_called_once_with(output, date)
      topics.assert_called_once_with(output, date)

  def response(self, content: bytes, length: int | None = None) -> io.BytesIO:
    response = io.BytesIO(content)
    response.headers = {"Content-Length": str(len(content) if length is None else length)}
    return response

  def test_fetches_all_seven_urls_with_existing_filename_pattern(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      output = pathlib.Path(directory)
      existing = output / "2026-12-02.OPAL_spoken-phrases.pdf"
      existing.write_bytes(b"previous PDF")

      with unittest.mock.patch.object(data_sources.oxford.fetch.urllib.request,
                                      "urlopen",
                                      side_effect=lambda *args, **kwargs: self.response(PDF_CONTENT)) as opened:
        data_sources.oxford.fetch.fetch_pdfs(output, datetime.date(2026, 12, 2))

      self.assertEqual(len(list(output.glob("*.pdf"))), 7)
      self.assertEqual(existing.read_bytes(), b"previous PDF")
      self.assertTrue((output / "2026-12-02.The_Oxford_3000_by_CEFR_level.pdf").exists())
      self.assertTrue((output / "2026-12-02.Oxford-Phrase-List.pdf").exists())
      self.assertEqual([call.args[0].full_url for call in opened.call_args_list], [
          data_sources.oxford.fetch.URL_BASE + path
          for path in data_sources.oxford.fetch.PDF_PATHS if "OPAL_spoken%20phrases.pdf" not in path
      ])

  def test_invalid_or_incomplete_download_preserves_existing_file(self) -> None:
    for content, length in [(b"<html>Access denied</html>", None), (PDF_CONTENT, len(PDF_CONTENT) + 1)]:
      with self.subTest(content=content, length=length), tempfile.TemporaryDirectory() as directory:
        destination = pathlib.Path(directory) / "existing.pdf"
        destination.write_bytes(b"original")

        with unittest.mock.patch.object(data_sources.oxford.fetch.urllib.request,
                                        "urlopen",
                                        return_value=self.response(content, length)):
          with self.assertRaises(ValueError):
            data_sources.oxford.fetch.download_pdf(
                data_sources.oxford.fetch.URL_BASE + data_sources.oxford.fetch.PDF_PATHS[0], destination)

        self.assertEqual(destination.read_bytes(), b"original")
        self.assertEqual(list(pathlib.Path(directory).iterdir()), [destination])

  def test_network_failure_preserves_existing_file(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      destination = pathlib.Path(directory) / "existing.pdf"
      destination.write_bytes(b"original")

      with unittest.mock.patch.object(data_sources.oxford.fetch.urllib.request,
                                      "urlopen",
                                      side_effect=data_sources.oxford.fetch.urllib.error.URLError("connection failed")):
        with self.assertRaises(data_sources.oxford.fetch.urllib.error.URLError):
          data_sources.oxford.fetch.download_pdf(
              data_sources.oxford.fetch.URL_BASE + data_sources.oxford.fetch.PDF_PATHS[0], destination)

      self.assertEqual(destination.read_bytes(), b"original")


if __name__ == "__main__":
  unittest.main()
