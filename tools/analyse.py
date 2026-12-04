"""Analyse dictionary headwords, entries, CEFR levels, and content coverage.

Sample output:

  headword(exclude phrases):
  entry:

  Oxford CEFR
    A1:
    A2:
    B1:
    B2:
    C1:
    C2:
    Other:

  Oxford Topics
    Animals:
    ...

  headword (POS + definition(s)):
  headword (IPA + POS + definition(s) + example(s)):
"""

import dataclasses
import pathlib
import typing

import yaml

PATH_BASE = pathlib.Path(__file__).resolve().parent.parent / "entries"
CEFR_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2", "Other")


@dataclasses.dataclass
class EntryCounts:
  entries: int = 0
  headwords: set[str] = dataclasses.field(default_factory=set)
  definitions: set[str] = dataclasses.field(default_factory=set)
  examples: set[str] = dataclasses.field(default_factory=set)
  cefr: dict[str, str] = dataclasses.field(default_factory=dict)
  topics: dict[str, set[str]] = dataclasses.field(default_factory=dict)

  def add(self, entry: dict[str, typing.Any]) -> None:
    headword = entry["headword"]
    if "ref" not in entry:
      self.entries += 1
    if any(character.isspace() for character in headword):
      return

    self.headwords.add(headword)
    if "ref" in entry:
      return

    for topic in entry.get("topics") or []:
      category = topic.partition(" - ")[0]
      self.topics.setdefault(category, set()).add(headword)

    oxford_cefr = bool({"oxford-3000", "oxford-5000"}.intersection(entry.get("vocabulary_lists") or []))
    level = self.cefr.get(headword, "Other")
    for part in entry.get("parts_of_speech") or []:
      candidate = part.get("cefr", "Other")
      if candidate in CEFR_LEVELS and CEFR_LEVELS.index(candidate) < CEFR_LEVELS.index(level):
        level = candidate
      if not (part.get("part_of_speech") or "").strip():
        continue

      for sense in part.get("senses") or []:
        if not (sense.get("definition") or "").strip():
          continue

        self.definitions.add(headword)
        if not (entry.get("ipa") or "").strip():
          continue

        if any((example.get("text") or "").strip() for example in sense.get("examples") or []):
          self.examples.add(headword)

    if level != "Other" or oxford_cefr or headword in self.cefr:
      self.cefr[headword] = level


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
  print(f"headword(exclude phrases): {len(counts.headwords):,}")
  print(f"entry: {counts.entries:,}")
  print("\nOxford CEFR")
  for level in CEFR_LEVELS:
    print(f"  {level}: {sum(value == level for value in counts.cefr.values()):,}")

  print("\nOxford Topics")
  for category, headwords in sorted(counts.topics.items()):
    print(f"  {category}: {len(headwords):,}")

  print(f"\nheadword (POS + definition(s)): {len(counts.definitions):,}")
  print(f"headword (IPA + POS + definition(s) + example(s)): {len(counts.examples):,}")


if __name__ == "__main__":
  main()
