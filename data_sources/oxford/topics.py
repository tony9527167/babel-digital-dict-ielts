"""Read Oxford topic navigation and complete topic word lists."""

import html.parser
import pathlib
import re
import urllib.parse

import data_sources.oxford.cefr
import data_sources.oxford.vocabulary
import data_sources.oxford.headwords

TOPICS_URL = "https://www.oxfordlearnersdictionaries.com/topic/"
TOPIC_PATH = re.compile(r"/topic/(?:category/)?[a-z0-9]+(?:[-_][a-z0-9]+)*/?")
PAGE_FILENAME = re.compile(r"Oxford-Topic-[a-z0-9_-]+\.html$")
HIERARCHY_FILENAME = re.compile(r"\d{4}\.\d{2}\.\d{2}\.topic\.(?P<category>[a-z0-9-]+)\.(?P<topic>[a-z0-9_-]+)\.html$")


class TopicPage(html.parser.HTMLParser):
  """Collect navigation and structured list rows, ignoring menus and audio."""

  def __init__(self) -> None:
    super().__init__()
    self.links: list[str] = []
    self.title: list[str] = []
    self.in_heading = False
    self.in_pos = False
    self.pos_text: list[str] = []
    self.current: data_sources.oxford.cefr.Entry | None = None
    self.entries: list[data_sources.oxford.cefr.Entry] = []

  def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
    attributes = dict(attrs)
    if tag == "a":
      self.links.append(attributes.get("href") or "")
    if tag == "h1":
      self.in_heading = True
    if tag == "li" and attributes.get("data-hw"):
      identity = (attributes.get("id") or "").split(":")
      if len(
          identity) != 3 or identity[0] != "l2" or identity[1] not in data_sources.oxford.vocabulary.TOPIC_CATEGORIES:
        raise ValueError(f"Unknown Oxford topic category for headword: {attributes['data-hw']}")

      levels = [
          value.upper() for key, value in attrs
          if key.startswith("data-") and value and value.upper() in data_sources.oxford.vocabulary.CEFR_LEVELS
      ]
      self.current = {
          "headword":
          data_sources.oxford.headwords.remove_trademarks(attributes["data-hw"] or ""),
          "level":
          min(levels, key=data_sources.oxford.vocabulary.CEFR_LEVELS.index) if levels else None,
          "pos": [],
          "homograph":
          None,
          "gloss":
          None,
          "page":
          1,
          "topics": [data_sources.oxford.vocabulary.TOPIC_CATEGORIES[identity[1]]],
          "subtopics": [
              key.removeprefix("data-").removesuffix("_t") for key, _ in attrs
              if key.startswith("data-") and key.endswith("_t")
          ]
      }
    if tag == "span" and self.current is not None and "pos" in (attributes.get("class") or "").split():
      self.in_pos = True
      self.pos_text = []

  def handle_data(self, data: str) -> None:
    if self.in_heading:
      self.title.append(data)
    if self.in_pos:
      self.pos_text.append(data)

  def handle_endtag(self, tag: str) -> None:
    if tag == "h1":
      self.in_heading = False
    if tag == "span" and self.in_pos and self.current is not None:
      label = " ".join("".join(self.pos_text).split())
      names = {name: abbreviation for abbreviation, name in data_sources.oxford.vocabulary.POS_NAMES.items()}
      self.current["word_class"] = label
      self.current["pos"] = [names[label]] if label in names else []
      self.in_pos = False
    if tag == "li" and self.current is not None:
      self.entries.append(self.current)
      self.current = None


def navigation_pages(page: TopicPage) -> list[str]:
  pages = set()
  base = urllib.parse.urlsplit(TOPICS_URL)
  for link in page.links:
    parsed = urllib.parse.urlsplit(urllib.parse.urljoin(TOPICS_URL, link))
    if parsed.scheme == base.scheme and parsed.netloc == base.netloc and TOPIC_PATH.fullmatch(parsed.path):
      pages.add(urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", "")))

  return sorted(pages)


def read_page(text: str, require_entries: bool = False) -> TopicPage:
  page = TopicPage()
  page.feed(text)
  if require_entries:
    title = " ".join("".join(page.title).split())
    if not title or not page.entries:
      raise ValueError("No Oxford topic entries or heading found in HTML")
    for entry in page.entries:
      entry["topics"] = list(dict.fromkeys([*entry.get("topics", []), title]))
  elif not navigation_pages(page):
    raise ValueError("No Oxford topic navigation found in HTML")

  return page


def parse_topic(path: pathlib.Path) -> list[data_sources.oxford.cefr.Entry]:
  hierarchy = HIERARCHY_FILENAME.fullmatch(path.name)
  if hierarchy is None and not PAGE_FILENAME.search(path.name):
    raise ValueError(f"Unsupported Oxford topic filename: {path.name}")

  page = read_page(path.read_text(encoding="utf-8"), require_entries=True)
  if hierarchy is not None:
    category = data_sources.oxford.vocabulary.TOPIC_CATEGORIES.get(hierarchy["category"].replace("-", "_"))
    title = " ".join("".join(page.title).split())
    if category is None or any(entry.get("topics", [None])[0] != category for entry in page.entries):
      raise ValueError(f"Oxford topic filename does not match page category: {path.name}")
    for entry in page.entries:
      entry["topics"] = list(dict.fromkeys([category, title]))

  return page.entries
