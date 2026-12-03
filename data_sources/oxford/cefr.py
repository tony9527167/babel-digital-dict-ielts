"""Parse the Oxford 3000/5000 CEFR vocabulary lists."""

import collections
import pathlib
import re
import typing

import pdfplumber
import pdfplumber.pdf

import data_sources.oxford.vocabulary
import data_sources.oxford.headwords


class EntryDetails(typing.TypedDict, total=False):
  topics: list[str]
  subtopics: list[str]
  word_class: str
  sublist: int
  functional_area: str
  illustrations: list[str]


class Entry(EntryDetails):
  headword: str
  level: str | None
  pos: list[str]
  homograph: int | None
  gloss: str | None
  page: int


LEVELS = set(data_sources.oxford.vocabulary.CEFR_LEVELS)

POS = (r"(?:indefinite article|definite article|infinitive marker|auxiliary v\.|modal v\.|"
       r"phrasal v\.|linking v\.|number|exclam\.?|pron\.?|prep\.|conj\.|"
       r"adj\.|adv\.|det\.?|n\.?|v\.?)")
ENTRY = re.compile(rf"(?P<head>.+?)\s+(?P<pos>{POS}(?:\s*[,/]\s*{POS})*)$")
HEAD = re.compile(r"(?P<word>.*?)(?P<homograph>\d+)?(?:\s+\((?P<gloss>[^()]*)\))?")


def column_starts(pdf: pdfplumber.pdf.PDF) -> list[float]:
  # Headwords repeatedly start at the same four x-coordinates.
  counts = collections.Counter(round(word["x0"], 1) for word in pdf.pages[0].extract_words())
  columns = counts.most_common(4)
  if len(columns) != 4 or columns[-1][1] < 10:
    raise ValueError("Could not locate four vocabulary columns on page 1")

  return sorted(x for x, _ in columns)


def parse_entry(text: str, level: str | None, page_number: int, *, require_level: bool = True) -> Entry:
  match = ENTRY.fullmatch(text)
  if match is None or (require_level and level is None):
    raise ValueError(f"Page {page_number}, level {level}: {text!r}")

  raw_head = match["head"]
  head = HEAD.fullmatch(re.sub(r"\s+(\d+)(?=\s*\(|$)", r"\1", raw_head))
  if head is None:
    raise ValueError(f"Page {page_number}: invalid headword {raw_head!r}")

  return {
      "headword":
      data_sources.oxford.headwords.remove_trademarks(head["word"]),
      "level":
      level,
      "pos": [
          part if part in data_sources.oxford.vocabulary.POS_NAMES else part + "."
          for part in re.split(r"\s*[,/]\s*", match["pos"])
      ],
      # A homograph number distinguishes separate entries with the same spelling.
      # In this PDF, "last1 (final) det." -> headword "last", homograph 1.
      # The PDF also prints "last1 (taking time) v." with the same number.
      # Preserve the source number; do not infer it from the meaning or POS.
      # No number -> None.
      "homograph":
      int(head["homograph"]) if head["homograph"] else None,
      # A gloss is a short meaning hint in parentheses, not a full definition.
      # "last1 (final) det." -> gloss "final": "the last bus".
      # "last1 (final) adv., n." also has gloss "final": "I arrived last".
      # "last1 (taking time) v." -> gloss "taking time": "The lesson lasts an hour".
      # Parentheses are removed from the stored gloss; no hint -> None.
      "gloss":
      head["gloss"],
      "page":
      page_number,
  }


def parse_cefr_pdf(path: str | pathlib.Path) -> list[Entry]:
  level: str | None = None
  entries: list[Entry] = []

  with pdfplumber.open(path) as pdf:
    starts = column_starts(pdf)

    for page in pdf.pages:
      top = 0
      if page.page_number == 1:
        intro = page.search(r"most important words to learn in English|which are listed here\.")
        if not intro:
          raise ValueError("Could not locate the page 1 introduction")

        top = intro[0]["bottom"]

      footer = page.search("Oxford University Press")
      bottom = footer[0]["top"] if footer else page.height
      edges = [x - 2 for x in starts] + [page.width]

      for start, left, right in zip(starts, edges, edges[1:]):
        column = page.within_bbox((left, top, right, bottom))
        pending = None

        for line in column.extract_text_lines(x_tolerance=1.5):
          text = " ".join(line["text"].split())
          if not text:
            continue

          if pending is not None and line["x0"] > start + 3:
            separator = "" if pending.endswith("/") else " "
            pending += separator + text
            continue

          if pending is not None:
            entries.append(parse_entry(pending, level, page.page_number))
            pending = None

          if text in LEVELS:
            level = text
          else:
            pending = text

        if pending is not None:
          entries.append(parse_entry(pending, level, page.page_number))

  return entries
