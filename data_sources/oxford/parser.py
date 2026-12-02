# cSpell:ignore indentless
"""Parse all Oxford vocabulary PDFs downloaded by fetch.py into JSON and DDDF YAML."""

import argparse
import collections
import copy
import json
import pathlib
import sys
import typing

import yaml

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from data_sources.oxford.cefr import Entry, parse_cefr_pdf, parse_entry
from data_sources.oxford.academic import parse_academic_phrases, parse_academic_words
from data_sources.oxford.phrases import parse_phrase_list
from data_sources.oxford.headwords import expand_phrase_headwords
from data_sources.oxford.vocabulary import CEFR_LEVELS, POS_NAMES

PATH_PDFS = pathlib.Path(__file__).resolve().parent
OXFORD_SOURCE = {
    "id": "oxford",
    "name": "Oxford Learner's Dictionary",
    "url": "https://www.oxfordlearnersdictionaries.com/wordlists/",
    "license": "Proprietary",
    "attribution": "(c) Oxford University Press",
}


def parse_pdf(path: str | pathlib.Path) -> list[Entry]:
  path = pathlib.Path(path)
  name = path.name
  if "The_Oxford_" in name and "_by_CEFR_level" in name:
    return parse_cefr_pdf(path)
  if "OPAL_" in name:
    if "single-words" in name:
      return parse_academic_words(path)
    if "phrases" in name:
      return parse_academic_phrases(path)
  if "Oxford-Phrase-List" in name:
    return parse_phrase_list(path)
  raise ValueError(f"Unsupported Oxford PDF filename: {path.name}")


class SourceDumper(yaml.SafeDumper):
  """Indent sequence items to match the repository's DDDF source files."""

  def increase_indent(self, flow: bool = False, indentless: bool = False) -> None:
    return super().increase_indent(flow, False)


def build_source(entries: list[Entry]) -> dict[str, typing.Any]:
  """Merge source records into DDDF entries without inventing missing content."""
  words: dict[str, dict[str, typing.Any]] = {}
  for entry in entries:
    if not entry["pos"]:
      for headword in expand_phrase_headwords(entry["headword"]):
        words.setdefault(headword, {"headword": headword, "source_ids": [OXFORD_SOURCE["id"]]})
      continue
    word = words.setdefault(entry["headword"], {"headword": entry["headword"], "source_ids": [OXFORD_SOURCE["id"]]})
    parts = word.setdefault("parts_of_speech", [])
    for abbreviation in entry["pos"]:
      name = POS_NAMES[abbreviation]
      part: dict[str, typing.Any] | None = next((part for part in parts if part["part_of_speech"] == name), None)
      if part is None:
        part = {"part_of_speech": name}
        if entry["level"] is not None:
          part["cefr"] = entry["level"]
        parts.append(part)
      elif entry["level"] is not None and ("cefr" not in part
                                           or CEFR_LEVELS.index(entry["level"]) < CEFR_LEVELS.index(part["cefr"])):
        part["cefr"] = entry["level"]

      if entry["gloss"]:
        senses = part.setdefault("senses", [])
        if not any(sense["definition"] == entry["gloss"] for sense in senses):
          senses.append({"definition": entry["gloss"], "source_ids": [OXFORD_SOURCE["id"]]})

  for word in words.values():
    sense_number = 0
    for source_part in word.get("parts_of_speech", []):
      for sense in source_part.get("senses", []):
        sense_number += 1
        sense["id"] = f"{word['headword']}.{sense_number}"

  return {
      "format": "DDDF",
      "version": 1,
      "language": "en",
      "sources": [copy.deepcopy(OXFORD_SOURCE)],
      "entries": list(words.values())
  }


def render_source(document: dict[str, typing.Any]) -> str:
  text = yaml.dump(document, Dumper=SourceDumper, allow_unicode=True, sort_keys=False, width=120)
  lines: list[str] = []
  for line in text.splitlines():
    if lines and (line in ("sources:", "entries:") or (line.lstrip().startswith("- ") and not lines[-1].endswith(":"))):
      lines.append("")
    lines.append(line)
  return "\n".join(lines) + "\n"


def write_results(path: pathlib.Path, entries: list[Entry]) -> None:
  path.with_suffix(".json").write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8",
                                       newline="\n")
  path.with_suffix(".yaml").write_text(render_source(build_source(entries)), encoding="utf-8", newline="\n")


def main() -> int:
  arguments = argparse.ArgumentParser(description=__doc__)
  arguments.add_argument("paths",
                         nargs="*",
                         type=pathlib.Path,
                         help="PDF files or directories (default: this directory)")
  options = arguments.parse_args()
  paths = sorted(
      {pdf
       for path in options.paths or [PATH_PDFS]
       for pdf in (path.glob("*.pdf") if path.is_dir() else [path])})
  if not paths:
    arguments.error("No PDF files found")
  try:
    for path in paths:
      if path.suffix.lower() != ".pdf":
        raise ValueError(f"Input file must be a PDF: {path}")
      entries = parse_pdf(path)
      if not entries:
        raise ValueError(f"No entries found in {path}")
      write_results(path, entries)
      print(f"{path.name}: {len(entries)} rows, {len({entry['headword'] for entry in entries})} unique headwords")
      levels = collections.Counter(entry["level"] for entry in entries if entry["level"] is not None)
      if levels:
        print(dict(levels))
  except (OSError, ValueError) as error:
    arguments.exit(1, f"Error: {error}\n")
  return 0


if __name__ == "__main__":
  sys.exit(main())
