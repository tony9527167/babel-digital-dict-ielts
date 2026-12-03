"""Parse saved Oxford Academic Word List browse pages."""

import pathlib
import re
import html.parser
import urllib.parse

import data_sources.oxford.cefr
import data_sources.oxford.headwords

AWL_URL = "https://www.oxfordlearnersdictionaries.com/wordlist/american_english/academic/"
AWL_SUBLIST_COUNT = 10
PAGE_FILENAME = re.compile(r"Oxford-AWL-sublist(?P<sublist>\d+)-page(?P<page>\d+)\.html$")


class AcademicWordListPage(html.parser.HTMLParser):
  """Read entry labels and list navigation, excluding dictionary and menu links."""

  def __init__(self) -> None:
    super().__init__()
    self.headwords: list[str] = []
    self.links: list[str] = []
    self.list_depth = 0
    self.anchor_text: list[str] | None = None

  def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
    attributes = dict(attrs)
    if tag == "ul":
      if self.list_depth or "wordlist-oxford3000" in (attributes.get("class") or "").split():
        self.list_depth += 1

    if tag == "a":
      href = attributes.get("href") or ""
      self.links.append(href)
      if self.list_depth and "/definition/american_english/" in href:
        self.anchor_text = []

  def handle_data(self, data: str) -> None:
    if self.anchor_text is not None:
      self.anchor_text.append(data)

  def handle_endtag(self, tag: str) -> None:
    if tag == "a" and self.anchor_text is not None:
      headword = data_sources.oxford.headwords.remove_trademarks(" ".join("".join(self.anchor_text).split()))
      if headword:
        self.headwords.append(headword)

      self.anchor_text = None

    if tag == "ul" and self.list_depth:
      self.list_depth -= 1


def read_page(text: str) -> AcademicWordListPage:
  page = AcademicWordListPage()
  page.feed(text)
  if not page.headwords:
    raise ValueError("No Academic Word List entries found in HTML")

  return page


def navigation_pages(page: AcademicWordListPage) -> list[tuple[str, int, int]]:
  pages = set()

  for link in page.links:
    url = urllib.parse.urljoin(AWL_URL, link)
    parsed = urllib.parse.urlsplit(url)
    base = urllib.parse.urlsplit(AWL_URL)
    if parsed.scheme != base.scheme or parsed.netloc != base.netloc:
      continue

    match = re.fullmatch(re.escape(base.path) + r"sublist([0-9]{2})/", parsed.path)
    query = re.fullmatch(r"(?:page=([1-9][0-9]*))?", parsed.query)
    if match and 1 <= int(match[1]) <= AWL_SUBLIST_COUNT and query and not parsed.fragment:
      pages.add((url, int(match[1]), int(query[1] or 1)))

  return sorted(pages)


def parse_awl(path: pathlib.Path) -> list[data_sources.oxford.cefr.Entry]:
  match = PAGE_FILENAME.search(path.name)
  if match is None:
    raise ValueError(f"Unsupported Academic Word List filename: {path.name}")

  sublist, page_number = int(match["sublist"]), int(match["page"])
  if not 1 <= sublist <= AWL_SUBLIST_COUNT or page_number < 1:
    raise ValueError(f"Invalid Academic Word List page: {path.name}")

  page = read_page(path.read_text(encoding="utf-8"))
  return [{
      "headword": headword,
      "level": None,
      "pos": [],
      "homograph": None,
      "gloss": None,
      "page": page_number,
      "sublist": sublist
  } for headword in dict.fromkeys(page.headwords)]
