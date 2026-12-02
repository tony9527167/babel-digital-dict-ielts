"""Parse the Oxford Phrase List, retaining CEFR and usage illustrations in JSON."""

import pathlib

import pdfplumber

import data_sources.oxford.cefr
import data_sources.oxford.pdf_layout

LEVEL_FONT_SIZE = 18
ILLUSTRATION_FONT = "MyriadPro-Light"


def parse_phrase_list(path: pathlib.Path) -> list[data_sources.oxford.cefr.Entry]:
  entries: list[data_sources.oxford.cefr.Entry] = []
  level: str | None = None
  current: data_sources.oxford.cefr.Entry | None = None

  with pdfplumber.open(path) as pdf:
    for page in pdf.pages:
      bottom = data_sources.oxford.pdf_layout.body_bottom(page)
      content = page.filter(lambda item: item["object_type"] == "char" and item["top"] < bottom and
                            (abs(item["size"] - data_sources.oxford.pdf_layout.BODY_FONT_SIZE) < data_sources.oxford.
                             pdf_layout.FONT_SIZE_TOLERANCE or abs(item[
                                 "size"] - LEVEL_FONT_SIZE) < data_sources.oxford.pdf_layout.FONT_SIZE_TOLERANCE))

      for start, lines in data_sources.oxford.pdf_layout.column_lines(content,
                                                                      data_sources.oxford.pdf_layout.COLUMN_STARTS[4]):
        for line in lines:
          text = " ".join(line["text"].split())
          if text in data_sources.oxford.cefr.LEVELS:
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
            if line["x0"] > start + 2 * data_sources.oxford.pdf_layout.CONTINUATION_INDENT_POINTS and illustrations:
              illustrations[-1] = data_sources.oxford.pdf_layout.join_continuation(illustrations[-1], text)
            else:
              illustrations.append(text)
          elif current is not None and line["x0"] > start + data_sources.oxford.pdf_layout.CONTINUATION_INDENT_POINTS:
            current["headword"] = data_sources.oxford.pdf_layout.join_continuation(current["headword"], text)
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
