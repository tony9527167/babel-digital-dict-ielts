"""Parse OPAL single-word sublists and functional phrase groups."""

import pathlib
import re
import collections

import pdfplumber
import pdfplumber.page

import data_sources.oxford.cefr
import data_sources.oxford.pdf_layout

SUBLIST_FONT_SIZE = 14

SUBLIST = re.compile(r"Sublist (\d+)$")
FUNCTIONAL_AREA = re.compile(r"(?P<number>\d+)\.\s+(?P<title>.+)")


def parse_academic_words(path: pathlib.Path) -> list[data_sources.oxford.cefr.Entry]:
  entries: list[data_sources.oxford.cefr.Entry] = []
  sublist: int | None = None

  with pdfplumber.open(path) as pdf:
    starts = tuple(data_sources.oxford.cefr.column_starts(pdf))

    for page in pdf.pages:
      title = page.search(r"(?:Spoken|Written) single words") if page.page_number == 1 else []
      top = title[0]["bottom"] if title else 0
      bottom = data_sources.oxford.pdf_layout.body_bottom(page)
      content = page.filter(lambda item: item["object_type"] == "char" and top <= item["top"] < bottom and
                            (abs(item["size"] - data_sources.oxford.pdf_layout.BODY_FONT_SIZE) < data_sources.oxford.
                             pdf_layout.FONT_SIZE_TOLERANCE or abs(item[
                                 "size"] - SUBLIST_FONT_SIZE) < data_sources.oxford.pdf_layout.FONT_SIZE_TOLERANCE))

      for _, lines in data_sources.oxford.pdf_layout.column_lines(content, starts):
        for line in lines:
          text = " ".join(line["text"].split())
          heading = SUBLIST.fullmatch(text)

          if heading:
            sublist = int(heading[1])
            continue

          if sublist is None:
            raise ValueError(f"Page {page.page_number}: word before sublist heading: {text!r}")

          # The written PDF prints "support n., v," with a trailing comma.
          entry = data_sources.oxford.cefr.parse_entry(text.rstrip(","), None, page.page_number, require_level=False)
          entry["sublist"] = sublist
          entries.append(entry)

  return entries


def phrase_columns(page: pdfplumber.page.Page) -> tuple[float, ...]:
  counts = collections.Counter(round(word["x0"], 1) for word in page.extract_words())
  # The written list changes from three to four columns on its final page.
  count = max(data_sources.oxford.pdf_layout.COLUMN_STARTS,
              key=lambda count: sum(counts[round(start, 1)]
                                    for start in data_sources.oxford.pdf_layout.COLUMN_STARTS[count][1:]))
  return data_sources.oxford.pdf_layout.COLUMN_STARTS[count]


def extract_phrase_group(page: pdfplumber.page.Page, area: str) -> list[data_sources.oxford.cefr.Entry]:
  entries: list[data_sources.oxford.cefr.Entry] = []

  for start, lines in data_sources.oxford.pdf_layout.column_lines(page, phrase_columns(page)):
    current: data_sources.oxford.cefr.Entry | None = None

    for line in lines:
      text = " ".join(line["text"].split())
      if current is not None and line["x0"] > start + data_sources.oxford.pdf_layout.CONTINUATION_INDENT_POINTS:
        current["headword"] = data_sources.oxford.pdf_layout.join_continuation(current["headword"], text)
      else:
        current = {
            "headword": text,
            "level": None,
            "pos": [],
            "homograph": None,
            "gloss": None,
            "page": page.page_number,
            "functional_area": area
        }
        entries.append(current)

  return entries


def parse_academic_phrases(path: pathlib.Path) -> list[data_sources.oxford.cefr.Entry]:
  entries: list[data_sources.oxford.cefr.Entry] = []
  area: str | None = None

  with pdfplumber.open(path) as pdf:
    for page in pdf.pages:
      headings = [line for line in page.extract_text_lines() if FUNCTIONAL_AREA.fullmatch(line["text"])]
      top = 0.0

      for heading in headings:
        if area is not None:
          entries.extend(extract_phrase_group(data_sources.oxford.pdf_layout.body_page(page, top, heading["top"]),
                                              area))

        m = FUNCTIONAL_AREA.fullmatch(heading["text"])
        area = m["title"] if m else None
        top = heading["bottom"]

      if area is not None:
        entries.extend(extract_phrase_group(data_sources.oxford.pdf_layout.body_page(page, top), area))

  return entries
