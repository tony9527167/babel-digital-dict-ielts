"""Read Oxford 3000/5000, OPAL and Phrase List HTML pages."""

import html.parser
import pathlib
import re
import urllib.parse

import data_sources.oxford.cefr
import data_sources.oxford.vocabulary

WORDLIST_URL = "https://www.oxfordlearnersdictionaries.com/wordlists/oxford3000-5000"
WORDLIST_FILENAME = "oxford3000-5000.html"
HTML_LISTS = {
    WORDLIST_FILENAME: WORDLIST_URL,
    "opal.html": "https://www.oxfordlearnersdictionaries.com/wordlists/opal",
    "oxford-phrase-list.html": "https://www.oxfordlearnersdictionaries.com/wordlists/oxford-phrase-list",
}
LEVEL_ATTRIBUTES = {
    "data-ox3000": "oxford-3000",
    "data-ox5000": "oxford-5000",
    "data-oxford_phrase_list": "oxford-phrase-list",
}
OPAL_ATTRIBUTES = ("data-opal_spoken", "data-opal_written", "data-opal_spoken_phrases", "data-opal_written_phrases")


def entry_for_attributes(attributes: dict[str, str | None]) -> data_sources.oxford.cefr.Entry:
  levels = [(attributes[key] or "").upper() for key in LEVEL_ATTRIBUTES if key in attributes]
  memberships = [identifier for key, identifier in LEVEL_ATTRIBUTES.items() if key in attributes]
  opal_lists = {key.removeprefix("data-opal_"): attributes[key] or "" for key in OPAL_ATTRIBUTES if key in attributes}
  if not attributes["data-hw"] or not (memberships or opal_lists) or any(
      level not in data_sources.oxford.vocabulary.CEFR_LEVELS for level in levels):
    raise ValueError(f"Invalid Oxford word-list row: {attributes}")

  entry: data_sources.oxford.cefr.Entry = {
      "headword": attributes["data-hw"],
      "level": min(levels, key=data_sources.oxford.vocabulary.CEFR_LEVELS.index) if levels else None,
      "pos": [],
      "homograph": None,
      "gloss": None,
      "page": 1,
      "vocabulary_lists": memberships + (["oxford-opal"] if opal_lists else []),
  }
  if opal_lists:
    entry["opal_lists"] = opal_lists
    for name, value in opal_lists.items():
      valid = re.fullmatch(r"[a-z]+(?:_[a-z]+)*", value) if name.endswith("phrases") else re.fullmatch(
          r"sublist_([1-9][0-9]*)", value)
      if not valid or (not name.endswith("phrases") and int(valid[1]) > (6 if name == "spoken" else 12)):
        raise ValueError(f"Invalid OPAL group: {name}={value}")

  return entry


class WordListPage(html.parser.HTMLParser):
  """Collect headwords, grammatical classes, levels and actual memberships."""

  def __init__(self) -> None:
    super().__init__()
    self.entries: list[data_sources.oxford.cefr.Entry] = []
    self.current: data_sources.oxford.cefr.Entry | None = None
    self.pos_text: list[str] | None = None

  def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
    attributes = dict(attrs)
    if tag == "li" and "data-hw" in attributes:
      if self.current is not None:
        raise ValueError("Unclosed Oxford word-list row")

      self.current = entry_for_attributes(attributes)
    if self.current is not None and attributes.get("data-src-mp3"):
      classes = (attributes.get("class") or "").split()
      url = urllib.parse.urljoin(WORDLIST_URL, attributes["data-src-mp3"])
      for accent, field in (("pron-uk", "uk_ipa_url"), ("pron-us", "us_ipa_url")):
        if accent in classes:
          self.current[field] = url

    if tag == "span" and self.current is not None and "pos" in (attributes.get("class") or "").split():
      self.pos_text = []

  def handle_data(self, data: str) -> None:
    if self.pos_text is not None:
      self.pos_text.append(data)

  def handle_endtag(self, tag: str) -> None:
    if tag == "span" and self.pos_text is not None and self.current is not None:
      label = " ".join("".join(self.pos_text).split())
      names = {name: abbreviation for abbreviation, name in data_sources.oxford.vocabulary.POS_NAMES.items()}
      names["ordinal number"] = "number"
      if label not in names:
        raise ValueError(f"Unknown Oxford word class: {label}")

      self.current["pos"] = [names[label]]
      self.pos_text = None
    if tag == "li" and self.current is not None:
      requires_pos = any(identifier in self.current.get("vocabulary_lists", [])
                         for identifier in ("oxford-3000", "oxford-5000"))
      if requires_pos and not self.current["pos"]:
        raise ValueError(f"Missing Oxford word class: {self.current['headword']}")

      self.entries.append(self.current)
      self.current = None


def read_page(text: str, filename: str = WORDLIST_FILENAME) -> list[data_sources.oxford.cefr.Entry]:
  page = WordListPage()
  page.feed(text)
  page.close()
  if not page.entries or page.current is not None:
    raise ValueError("No complete Oxford word list found in HTML")

  expected = {
      WORDLIST_FILENAME: {"oxford-3000", "oxford-5000"},
      "opal.html": {"oxford-opal"},
      "oxford-phrase-list.html": {"oxford-phrase-list"},
  }[filename]
  actual = {identifier for entry in page.entries for identifier in entry.get("vocabulary_lists", [])}
  if actual != expected:
    raise ValueError(f"Unexpected list membership in {filename}: {actual}")

  if filename == "opal.html":
    actual_groups = {name for entry in page.entries for name in entry.get("opal_lists", {})}
    if actual_groups != {key.removeprefix("data-opal_") for key in OPAL_ATTRIBUTES}:
      raise ValueError("Incomplete OPAL HTML: expected all four lists")

  return page.entries


def parse_wordlist(path: pathlib.Path) -> list[data_sources.oxford.cefr.Entry]:
  return read_page(path.read_text(encoding="utf-8"), path.name)
