"""Parse the Oxford Phrase List, retaining CEFR and usage illustrations in JSON."""

import pathlib

import pdfplumber

from .cefr import Entry, LEVELS
from .pdf_layout import (BODY_FONT_SIZE, FONT_SIZE_TOLERANCE, COLUMN_STARTS, CONTINUATION_INDENT_POINTS, body_bottom,
                         column_lines, join_continuation)

LEVEL_FONT_SIZE = 18
ILLUSTRATION_FONT = "MyriadPro-Light"


def parse_phrase_list(path: pathlib.Path) -> list[Entry]:
  entries: list[Entry] = []
  level: str | None = None
  current: Entry | None = None
  with pdfplumber.open(path) as pdf:
    for page in pdf.pages:
      bottom = body_bottom(page)
      content = page.filter(lambda item: item["object_type"] == "char" and item["top"] < bottom and (abs(item[
          "size"] - BODY_FONT_SIZE) < FONT_SIZE_TOLERANCE or abs(item["size"] - LEVEL_FONT_SIZE) < FONT_SIZE_TOLERANCE))
      for start, lines in column_lines(content, COLUMN_STARTS[4]):
        for line in lines:
          text = " ".join(line["text"].split())
          if text in LEVELS:
            level = text
            continue
          if level is None:
            raise ValueError(f"Page {page.page_number}: phrase before CEFR heading: {text!r}")
          is_illustration = all(char["fontname"].endswith(ILLUSTRATION_FONT) for char in line["chars"]
                                if char["text"].strip())
          if is_illustration:
            if current is None:
              raise ValueError(f"Page {page.page_number}: illustration before phrase: {text!r}")
            illustrations = current.setdefault("illustrations", [])
            if line["x0"] > start + 2 * CONTINUATION_INDENT_POINTS and illustrations:
              illustrations[-1] = join_continuation(illustrations[-1], text)
            else:
              illustrations.append(text)
          elif current is not None and line["x0"] > start + CONTINUATION_INDENT_POINTS:
            current["headword"] = join_continuation(current["headword"], text)
          else:
            current = {
                "headword": text,
                "level": level,
                "pos": [],
                "homograph": None,
                "gloss": None,
                "page": page.page_number
            }
            entries.append(current)
  return entries
