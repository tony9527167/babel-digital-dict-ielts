#!/usr/bin/env python3
"""Fill existing DDDF headwords with English definitions and Chinese glosses from ECDICT."""

import argparse
import collections
import csv
import pathlib
import re
import sys
import typing

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import data_sources.metadata
import tools.dddf_pos
import tools.merge_data_sources

PATH_BASE = pathlib.Path(__file__).resolve().parent.parent
POS_ABBREVIATIONS = {
    "n": tools.dddf_pos.POS_NOUN,
    "v": tools.dddf_pos.POS_VERB,
    "vt": tools.dddf_pos.POS_VERB,
    "vi": tools.dddf_pos.POS_VERB,
    "a": tools.dddf_pos.POS_ADJECTIVE,
    "adj": tools.dddf_pos.POS_ADJECTIVE,
    "s": tools.dddf_pos.POS_ADJECTIVE,
    "r": tools.dddf_pos.POS_ADVERB,
    "adv": tools.dddf_pos.POS_ADVERB,
    "prep": tools.dddf_pos.POS_PREPOSITION,
    "pron": tools.dddf_pos.POS_PRONOUN,
    "conj": tools.dddf_pos.POS_CONJUNCTION,
    "interj": tools.dddf_pos.POS_EXCLAMATION,
    "int": tools.dddf_pos.POS_EXCLAMATION,
    "det": tools.dddf_pos.POS_DETERMINER,
    "art": tools.dddf_pos.POS_ARTICLE,
    "num": tools.dddf_pos.POS_NUMBER,
}
DEFINITION_PREFIX = re.compile(r"^([a-z]+)\.?\s+(.+)$")


def definition_key(definition: str) -> str:
  return tools.merge_data_sources.normalize(definition).rstrip(".")


def parse_definitions(text: str) -> list[tuple[str, str]]:
  """Decode literal CSV newline escapes and accept only recognised POS prefixes."""
  definitions: list[tuple[str, str]] = []
  for line in text.replace("\\n", "\n").splitlines():
    match = DEFINITION_PREFIX.fullmatch(line.strip())
    if match is None or match[1] not in POS_ABBREVIATIONS:
      continue

    part = tools.dddf_pos.PARTS_OF_SPEECH[POS_ABBREVIATIONS[match[1]]]
    definition = match[2].strip()
    if not any(part == previous_part and definition_key(definition) == definition_key(previous)
               for previous_part, previous in definitions):
      definitions.append((part, definition))

  return definitions


def parse_translations(text: str) -> dict[str, str]:
  """Group explicitly labelled Chinese glosses by POS, without guessing unlabelled text."""
  grouped: dict[str, list[str]] = {}
  for part, gloss in parse_definitions(text.replace("\\r", "")):
    values = grouped.setdefault(part, [])
    if gloss not in values:
      values.append(gloss)

  return {part: "; ".join(values) for part, values in grouped.items()}


def load_definitions(path: pathlib.Path,
                     headwords: set[str],
                     translations: dict[str, dict[str, str]] | None = None) -> dict[str, list[tuple[str, str]]]:
  """Stream the upstream CSV once, keeping only requested headwords in memory."""
  result: dict[str, list[tuple[str, str]]] = {}
  with path.open(encoding="utf-8-sig", newline="") as stream:
    reader = csv.DictReader(stream)
    if not {"word", "definition"}.issubset(reader.fieldnames or []):
      raise ValueError(f"{path}: expected word and definition CSV columns")

    for row in reader:
      headword = tools.merge_data_sources.normalize(row.get("word") or "")
      if headword not in headwords:
        continue

      definitions = result.setdefault(headword, [])
      if translations is not None:
        grouped = translations.setdefault(headword, {})
        for part, gloss in parse_translations(row.get("translation") or "").items():
          if part not in grouped:
            grouped[part] = gloss

      for part, definition in parse_definitions(row.get("definition") or ""):
        if not any(part == previous_part and definition_key(definition) == definition_key(previous)
                   for previous_part, previous in definitions):
          definitions.append((part, definition))

  return result


def fill_entry(entry: typing.MutableMapping[str, typing.Any], definitions: list[tuple[str, str]]) -> int:
  """Append missing senses without changing curated values, IDs or references."""
  if "ref" in entry or not definitions:
    return 0

  groups: list[typing.Any] = entry.setdefault("parts_of_speech", [])
  identifiers = {sense["id"] for group in groups for sense in group.get("senses", [])}
  next_number = 1
  added = 0
  for part, definition in definitions:
    group: typing.Any = next((group for group in groups if group["part_of_speech"] == part), None)
    if group is None:
      group = {"part_of_speech": part}
      groups.append(group)

    senses = group.setdefault("senses", [])
    if any(definition_key(sense.get("definition", "")) == definition_key(definition) for sense in senses):
      continue

    while f"{entry['headword']}.{next_number}" in identifiers:
      next_number += 1

    identifier = f"{entry['headword']}.{next_number}"
    identifiers.add(identifier)
    senses.append({"id": identifier, "definition": definition, "source_ids": ["ecdict"]})
    added += 1

  return added


def fill_translations(entry: typing.MutableMapping[str, typing.Any], translations: dict[str, str]) -> int:
  """Fill absent Chinese glosses on attributed ECDICT senses only."""
  if "ref" in entry:
    return 0

  added = 0
  for group in entry.get("parts_of_speech", []):
    gloss = translations.get(group["part_of_speech"])
    if not gloss:
      continue

    for sense in group.get("senses", []):
      if "ecdict" not in sense.get("source_ids", []):
        continue

      translated = sense.setdefault("translations", {})
      if not translated.get("zh-CN"):
        translated["zh-CN"] = gloss
        added += 1

  return added


def merge_entries(csv_path: pathlib.Path, entries_path: pathlib.Path, dry_run: bool) -> collections.Counter[str]:
  paths = sorted(set(entries_path.glob("*.yaml")) | set(entries_path.glob("*.yml")))
  if not paths:
    raise ValueError(f"{entries_path}: no entry YAML files found")

  headwords = set()
  for path in paths:
    print(f"Collecting headwords from {path.name}", flush=True)
    document = tools.merge_data_sources.load_document(path)
    headwords.update(
        tools.merge_data_sources.normalize(entry["headword"]) for entry in document["entries"] if "ref" not in entry)

  print(f"Querying {len(headwords)} headwords in {csv_path}", flush=True)
  translations: dict[str, dict[str, str]] = {}
  definitions = load_definitions(csv_path, headwords, translations)
  counts: collections.Counter[str] = collections.Counter()
  pending: list[tuple[pathlib.Path, str]] = []
  for path in paths:
    print(f"Processing {path.name}", flush=True)
    document = tools.merge_data_sources.load_document(path)
    added = 0
    translated = 0
    for entry in document["entries"]:
      if "ref" in entry:
        counts["references skipped"] += 1
        continue

      matches = definitions.get(tools.merge_data_sources.normalize(entry["headword"]), [])
      if not matches:
        counts["headwords without usable definitions"] += 1
        continue

      count = fill_entry(entry, matches)
      translation_count = fill_translations(entry,
                                            translations.get(tools.merge_data_sources.normalize(entry["headword"]), {}))
      counts["entries updated"] += bool(count or translation_count)
      added += count
      translated += translation_count

    if not (added or translated):
      continue

    if translated:
      tools.merge_data_sources.merge_value(document, {"translations": ["zh-CN"]})
    tools.merge_data_sources.merge_value(document, {"sources": [data_sources.metadata.SOURCES["ecdict"]]})
    pending.append((path, tools.merge_data_sources.render(document)))
    counts["senses added"] += added
    counts["Chinese translations added"] += translated

  if not dry_run:
    for path, text in pending:
      path.write_text(text, encoding="utf-8", newline="\n")

  counts["files to update" if dry_run else "files updated"] = len(pending)
  return counts


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("ecdict", type=pathlib.Path, help="ECDICT repository directory or CSV file")
  parser.add_argument("--entries", type=pathlib.Path, default=PATH_BASE / "entries")
  parser.add_argument("--dry-run", action="store_true")
  options = parser.parse_args()
  csv_path = options.ecdict / "ecdict.csv" if options.ecdict.is_dir() else options.ecdict
  try:
    counts = merge_entries(csv_path, options.entries, options.dry_run)
  except (ValueError, OSError, csv.Error) as error:
    parser.exit(1, f"{error}\n")

  for label, count in counts.items():
    print(f"{label}: {count}")
  return 0


if __name__ == "__main__":
  sys.exit(main())
