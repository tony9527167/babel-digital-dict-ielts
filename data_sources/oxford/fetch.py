"""Download Oxford vocabulary and topic HTML pages."""

import argparse
import pathlib
import sys
import os.path
import tempfile
import urllib.error
import urllib.parse
import urllib.request

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

import data_sources.oxford.wordlist
import data_sources.oxford.awl
import data_sources.oxford.topics
import data_sources.oxford.vocabulary
import tools.timing

PATH_BASE = pathlib.Path(__file__).resolve().parent
PATH_OUTPUT = os.path.join(PATH_BASE, "assets")

DOWNLOAD_TIMEOUT_SECONDS = 60


def download_content(url: str) -> bytes:
  request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "text/html"})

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


@tools.timing.time_it
def fetch_wordlist(directory: pathlib.Path, filename: str = data_sources.oxford.wordlist.WORDLIST_FILENAME) -> None:
  directory.mkdir(parents=True, exist_ok=True)
  destination = directory / filename
  if destination.exists():
    data_sources.oxford.wordlist.parse_wordlist(destination)
    print(f"Skipped {destination.name}")
    return

  content = download_content(data_sources.oxford.wordlist.HTML_LISTS[filename])
  data_sources.oxford.wordlist.read_page(content.decode("utf-8"), filename)
  replace_download(content, destination)
  print(f"Downloaded {destination.name}")


@tools.timing.time_it
def fetch_awl(directory: pathlib.Path) -> None:
  directory.mkdir(parents=True, exist_ok=True)
  pending = [(data_sources.oxford.awl.AWL_URL, 1, 1)]
  visited = set()

  while pending:
    url, sublist, page_number = pending.pop(0)
    identity = (sublist, page_number)
    if identity in visited:
      continue

    destination = directory / f"Oxford-AWL-sublist{sublist:02}-page{page_number:02}.html"
    if destination.exists():
      page = data_sources.oxford.awl.read_page(destination.read_text(encoding="utf-8"))
      print(f"Skipped {destination.name}")
    else:
      content = download_content(url)
      page = data_sources.oxford.awl.read_page(content.decode("utf-8"))
      replace_download(content, destination)
      print(f"Downloaded {destination.name}")

    visited.add(identity)
    pending.extend(data_sources.oxford.awl.navigation_pages(page))

  if {sublist for sublist, _ in visited} != set(range(1, data_sources.oxford.awl.AWL_SUBLIST_COUNT + 1)):
    raise ValueError("Incomplete Academic Word List download: expected all sublists")


def read_topic_navigation(url: str, destination: pathlib.Path) -> data_sources.oxford.topics.TopicPage:
  """Load cached navigation or validate and save a missing page."""
  if destination.exists():
    page = data_sources.oxford.topics.read_page(destination.read_text(encoding="utf-8"))
    print(f"Skipped {destination.name}")
    return page

  content = download_content(url)
  page = data_sources.oxford.topics.read_page(content.decode("utf-8"))
  destination.parent.mkdir(parents=True, exist_ok=True)
  replace_download(content, destination)
  print(f"Downloaded {destination.name}")
  return page


@tools.timing.time_it
def fetch_topics(directory: pathlib.Path) -> None:
  directory.mkdir(parents=True, exist_ok=True)
  navigation = directory / "navigation"
  index = read_topic_navigation(data_sources.oxford.topics.TOPICS_URL, navigation / "topics.html")
  visited: set[tuple[str, str]] = set()

  for category_url in data_sources.oxford.topics.navigation_pages(index):
    category_name = urllib.parse.urlsplit(category_url).path.rsplit("/", 1)[1]
    category_page = read_topic_navigation(category_url, navigation / f"category.{category_name}.html")
    category_label = " ".join("".join(category_page.title).split())
    category_key = category_label.lower().replace(" ", "_")
    if category_key not in data_sources.oxford.vocabulary.TOPIC_CATEGORIES:
      raise ValueError(f"Unknown Oxford topic category: {category_label}")

    category_slug = category_key.replace("_", "-")
    for topic_url in data_sources.oxford.topics.navigation_pages(category_page):
      if "/category/" in urllib.parse.urlsplit(topic_url).path:
        continue

      identity = (category_slug, topic_url)
      if identity in visited:
        continue

      visited.add(identity)
      topic_slug = urllib.parse.urlsplit(topic_url).path.rsplit("/", 1)[1]
      destination = directory / f"topic.{category_slug}.{topic_slug}.html"
      if destination.exists():
        print(f"Skipped {destination.name}")
        continue

      content = download_content(topic_url)
      page = data_sources.oxford.topics.read_page(content.decode("utf-8"), require_entries=True)
      if any(entry.get("topics", [""])[0].partition(" - ")[0] != category_label for entry in page.entries):
        raise ValueError(f"Oxford topic page does not match category {category_label}: {topic_url}")

      replace_download(content, destination)
      print(f"Downloaded {destination.name}")


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--output", type=pathlib.Path, default=PATH_OUTPUT, help="Destination directory")
  options = parser.parse_args()

  try:
    fetch_wordlist(directory=options.output, filename="oxford3000-5000.html")
    fetch_wordlist(directory=options.output, filename="opal.html")
    fetch_wordlist(directory=options.output, filename="oxford-phrase-list.html")
    fetch_awl(directory=options.output)
    fetch_topics(directory=options.output)
  except (OSError, ValueError, urllib.error.URLError) as error:
    print(f"Download failed: {error}", file=sys.stderr)
    return 1

  return 0


if __name__ == "__main__":
  sys.exit(main())
