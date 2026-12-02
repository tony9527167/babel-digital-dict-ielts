"""This script parses The Oxford 3000 and The Oxford 5000 PDF files."""
import json
import pathlib
import re
import sys
import collections
import typing

import pdfplumber
import pdfplumber.pdf
import yaml

if __package__:
  from .vocabulary import CEFR_LEVELS, POS_NAMES
else:
  from vocabulary import CEFR_LEVELS, POS_NAMES


class Entry(typing.TypedDict):
  headword: str
  level: str
  pos: list[str]
  homograph: int | None
  gloss: str | None
  page: int


LEVELS = set(CEFR_LEVELS)

POS = (r"(?:indefinite article|definite article|infinitive marker|auxiliary v\.|modal v\.|"
       r"phrasal v\.|number|exclam\.|pron\.|prep\.|conj\.|"
       r"adj\.|adv\.|det\.|n\.|v\.)")
ENTRY = re.compile(rf"(?P<head>.+?)\s+(?P<pos>{POS}(?:\s*[,/]\s*{POS})*)$")
HEAD = re.compile(r"(?P<word>.*?)(?P<homograph>\d+)?(?:\s+\((?P<gloss>[^()]*)\))?")


def column_starts(pdf: pdfplumber.pdf.PDF) -> list[float]:
  # Headwords repeatedly start at the same four x-coordinates.
  counts = collections.Counter(round(word["x0"], 1) for word in pdf.pages[0].extract_words())
  columns = counts.most_common(4)
  if len(columns) != 4 or columns[-1][1] < 10:
    raise ValueError("Could not locate four vocabulary columns on page 1")
  return sorted(x for x, _ in columns)


def parse_entry(text: str, level: str | None, page_number: int) -> Entry:
  match = ENTRY.fullmatch(text)
  if match is None or level is None:
    raise ValueError(f"Page {page_number}, level {level}: {text!r}")

  raw_head = match["head"]
  head = HEAD.fullmatch(re.sub(r"\s+(\d+)(?=\s*\(|$)", r"\1", raw_head))
  if head is None:
    raise ValueError(f"Page {page_number}: invalid headword {raw_head!r}")
  return {
      "headword": head["word"],
      "level": level,
      "pos": re.split(r"\s*[,/]\s*", match["pos"]),
      # A homograph number distinguishes separate entries with the same spelling.
      # In this PDF, "last1 (final) det." -> headword "last", homograph 1.
      # The PDF also prints "last1 (taking time) v." with the same number.
      # Preserve the source number; do not infer it from the meaning or POS.
      # No number -> None.
      "homograph": int(head["homograph"]) if head["homograph"] else None,
      # A gloss is a short meaning hint in parentheses, not a full definition.
      # "last1 (final) det." -> gloss "final": "the last bus".
      # "last1 (final) adv., n." also has gloss "final": "I arrived last".
      # "last1 (taking time) v." -> gloss "taking time": "The lesson lasts an hour".
      # Parentheses are removed from the stored gloss; no hint -> None.
      "gloss": head["gloss"],
      "page": page_number,
  }


def parse_pdf(path: str | pathlib.Path) -> list[Entry]:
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


class SourceDumper(yaml.SafeDumper):
  """Indent sequence items to match the repository's DDDF source files."""

  # cSpell:ignore indentless
  def increase_indent(self, flow: bool = False, indentless: bool = False) -> None:
    return super().increase_indent(flow, False)


def build_source(entries: list[Entry]) -> dict[str, typing.Any]:
  """Merge source records into DDDF entries without inventing missing content."""
  words: dict[str, dict[str, typing.Any]] = {}
  for entry in entries:
    word = words.setdefault(entry["headword"], {"headword": entry["headword"], "parts_of_speech": []})
    parts = word["parts_of_speech"]
    for abbreviation in entry["pos"]:
      name = POS_NAMES[abbreviation]
      part: dict[str, typing.Any] | None = next((part for part in parts if part["part_of_speech"] == name), None)
      if part is None:
        part = {"part_of_speech": name, "cefr": entry["level"]}
        parts.append(part)
      elif CEFR_LEVELS.index(entry["level"]) < CEFR_LEVELS.index(part["cefr"]):
        part["cefr"] = entry["level"]

      if entry["gloss"]:
        senses = part.setdefault("senses", [])
        if not any(sense["definition"] == entry["gloss"] for sense in senses):
          senses.append({"definition": entry["gloss"]})

  for word in words.values():
    sense_number = 0
    for source_part in word["parts_of_speech"]:
      for sense in source_part.get("senses", []):
        sense_number += 1
        sense["id"] = f"{word['headword']}.{sense_number}"

  return {"format": "DDDF", "version": 1, "language": "en", "entries": list(words.values())}


def render_source(document: dict[str, typing.Any]) -> str:
  text = yaml.dump(document, Dumper=SourceDumper, allow_unicode=True, sort_keys=False, width=120)
  lines: list[str] = []
  for line in text.splitlines():
    if lines and (line == "entries:" or (line.lstrip().startswith("- ") and not lines[-1].endswith(":"))):
      lines.append("")
    lines.append(line)
  return "\n".join(lines) + "\n"


def write_results(path: pathlib.Path, entries: list[Entry]) -> None:
  path.with_suffix(".json").write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8",
                                       newline="\n")
  path.with_suffix(".yaml").write_text(render_source(build_source(entries)), encoding="utf-8", newline="\n")


def main() -> None:
  if len(sys.argv) != 2:
    print("Usage: python parser.py <pdf_file>")
    sys.exit(1)

  path = pathlib.Path(sys.argv[1])
  if path.suffix != ".pdf":
    print("Error: Input file must be a PDF")
    sys.exit(1)

  entries = parse_pdf(path)
  write_results(path, entries)
  print(f"{len(entries)} rows")
  print(dict(collections.Counter(entry["level"] for entry in entries)))
  print(f"unique words: {len(set(entry['headword'] for entry in entries))}")


if __name__ == "__main__":
  main()
