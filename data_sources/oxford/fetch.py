"""Download Oxford vocabulary PDFs and Academic Word List HTML pages."""

import argparse
import datetime
import pathlib
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

import data_sources.oxford.awl

URL_BASE = "https://www.oxfordlearnersdictionaries.com/external/pdf/wordlists/"
PDF_PATHS = (
    "oxford-3000-5000/The_Oxford_3000_by_CEFR_level.pdf",
    "oxford-3000-5000/The_Oxford_5000_by_CEFR_level.pdf",
    "opal/OPAL_spoken%20phrases.pdf",
    "opal/OPAL_written%20phrases.pdf",
    "opal/OPAL_spoken%20single%20words.pdf",
    "opal/OPAL_written%20single%20words.pdf",
    "oxford-phrase-list/Oxford%20Phrase%20List.pdf",
)
PATH_OUTPUT = pathlib.Path(__file__).resolve().parent
DOWNLOAD_TIMEOUT_SECONDS = 60
SHANGHAI_TIMEZONE = datetime.timezone(datetime.timedelta(hours=8))


def download_content(url: str) -> bytes:
  request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/pdf"})

  with urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response:
    content = response.read()
    expected_size = response.headers.get("Content-Length")

  if expected_size is not None and len(content) != int(expected_size):
    raise ValueError(f"{url}: incomplete download")

  return content


def replace_download(content: bytes, destination: pathlib.Path) -> None:
  """Replace an existing snapshot only after validation succeeds."""
  temporary_path: pathlib.Path | None = None

  try:
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".tmp", delete=False) as temporary:
      temporary_path = pathlib.Path(temporary.name)
      temporary.write(content)

    temporary_path.replace(destination)
  finally:
    if temporary_path is not None:
      temporary_path.unlink(missing_ok=True)


def download_pdf(url: str, destination: pathlib.Path) -> None:
  content = download_content(url)
  if not content.startswith(b"%PDF-"):
    raise ValueError(f"{url}: response is not a PDF")

  replace_download(content, destination)


def fetch_awl(directory: pathlib.Path, date: datetime.date) -> None:
  directory.mkdir(parents=True, exist_ok=True)
  pending = [(data_sources.oxford.awl.AWL_URL, 1, 1)]
  visited = set()

  while pending:
    url, sublist, page_number = pending.pop(0)
    identity = (sublist, page_number)
    if identity in visited:
      continue

    content = download_content(url)
    page = data_sources.oxford.awl.read_page(content.decode("utf-8"))
    destination = directory / f"{date.isoformat()}.Oxford-AWL-sublist{sublist:02}-page{page_number:02}.html"
    replace_download(content, destination)
    print(f"Downloaded {destination.name}")
    visited.add(identity)
    pending.extend(data_sources.oxford.awl.navigation_pages(page))

  if {sublist for sublist, _ in visited} != set(range(1, data_sources.oxford.awl.AWL_SUBLIST_COUNT + 1)):
    raise ValueError("Incomplete Academic Word List download: expected all sublists")


def fetch_pdfs(directory: pathlib.Path, date: datetime.date) -> None:
  directory.mkdir(parents=True, exist_ok=True)

  for relative_url in PDF_PATHS:
    filename = urllib.parse.unquote(relative_url.rsplit("/", 1)[1]).replace(" ", "-")
    destination = directory / f"{date.isoformat()}.{filename}"
    download_pdf(URL_BASE + relative_url, destination)
    print(f"Downloaded {destination.name}")


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--output", type=pathlib.Path, default=PATH_OUTPUT, help="Destination directory")
  parser.add_argument("--date",
                      type=datetime.date.fromisoformat,
                      default=datetime.datetime.now(SHANGHAI_TIMEZONE).date(),
                      help="Filename date: YYYY-MM-DD (default: today in Shanghai)")
  options = parser.parse_args()

  try:
    fetch_pdfs(options.output, options.date)
    fetch_awl(options.output, options.date)
  except (OSError, ValueError, urllib.error.URLError) as error:
    print(f"Download failed: {error}", file=sys.stderr)
    return 1

  return 0


if __name__ == "__main__":
  sys.exit(main())
