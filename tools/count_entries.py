#!/usr/bin/env python3
"""Count full entries, unique headwords, and cumulative sense coverage (requires PyYAML)."""

import dataclasses
import pathlib
import typing

import yaml

PATH_BASE = pathlib.Path(__file__).resolve().parent.parent / "entries"


@dataclasses.dataclass
class EntryCounts:
  entries: int = 0
  headwords: set[str] = dataclasses.field(default_factory=set)
  definitions: set[str] = dataclasses.field(default_factory=set)
  examples: set[str] = dataclasses.field(default_factory=set)
  translations: set[str] = dataclasses.field(default_factory=set)

  def add(self, entry: dict[str, typing.Any]) -> None:
    headword = entry["headword"]
    self.headwords.add(headword)
    if "ref" in entry:
      return

    self.entries += 1
    for part in entry.get("parts_of_speech") or []:
      for sense in part.get("senses") or []:
        if not (sense.get("definition") or "").strip():
          continue

        self.definitions.add(headword)
        if not any((example.get("text") or "").strip() for example in sense.get("examples") or []):
          continue

        self.examples.add(headword)
        if any((value or "").strip() for value in (sense.get("translations") or {}).values()):
          self.translations.add(headword)


def count_entries(directory: pathlib.Path) -> EntryCounts:
  files = sorted(directory.glob("words.*.yaml"))
  if not files:
    raise SystemExit(f"No words.*.yaml files found in {directory}.")

  counts = EntryCounts()
  for path in files:
    with path.open(encoding="utf-8") as source:
      document = yaml.safe_load(source)

    for entry in document.get("entries") or []:
      counts.add(entry)

  return counts


def main() -> None:
  counts = count_entries(PATH_BASE)
  print(f"Entries (excluding references): {counts.entries:,}")
  print(f"Headwords (unique, including references): {len(counts.headwords):,}")
  print(f"Headwords with definition: {len(counts.definitions):,}")
  print(f"Headwords with definition + examples: {len(counts.examples):,}")
  print(f"Headwords with definition + examples + translations: {len(counts.translations):,}")


if __name__ == "__main__":
  main()
