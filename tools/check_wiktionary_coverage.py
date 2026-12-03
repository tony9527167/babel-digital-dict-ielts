#!/usr/bin/env python3
"""Check whether English Wiktionary records cover all YAML headwords, including references."""

import argparse
import io
import json
import os.path
import pathlib
import sys

import yaml

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import tools.timing

PATH_BASE = pathlib.Path(__file__).resolve().parent.parent

PATH_ENTRIES = PATH_BASE / "entries"
PATH_SOURCE = os.path.join(PATH_BASE, "data_sources", "wiktionary", "assets", "simple-extract.jsonl")


@tools.timing.time_it
def load_headwords(directory: pathlib.Path) -> dict[str, set[str]]:
  paths = sorted(directory.glob("words.*.yaml"))
  if not paths:
    raise ValueError(f"No words.*.yaml files found in {directory}")

  headwords: dict[str, set[str]] = {}
  for path in paths:
    with path.open(encoding="utf-8") as source:
      document = yaml.safe_load(source)

    for entry in document["entries"]:
      headword = entry["headword"]
      if not isinstance(headword, str) or not headword.strip():
        raise ValueError(f"Invalid headword in {path}")

      headwords.setdefault(headword.strip().casefold(), set()).add(headword)

  return headwords


def find_covered_headwords(path: pathlib.Path, headwords: set[str]) -> set[str]:
  found: set[str] = set()
  with path.open(encoding="utf-8") as source:
    for line_number, line in enumerate(source, start=1):
      if not line.strip():
        continue

      try:
        record = json.loads(line)
        if not isinstance(record, dict):
          raise ValueError("Expected a JSON object")
        if record.get("lang_code") != "en":
          continue

        word = record["word"]
        if not isinstance(word, str) or not word.strip():
          raise ValueError("Expected a non-empty word string")

        key = word.strip().casefold()
        if key in headwords:
          found.add(key)

      except (ValueError, KeyError) as error:
        raise ValueError(f"{path}:{line_number}: {error}") from error

  return found


def main() -> int:
  if isinstance(sys.stdout, io.TextIOWrapper):
    sys.stdout.reconfigure(encoding="utf-8")

  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--entries", type=pathlib.Path, default=PATH_ENTRIES)
  parser.add_argument("--source", type=pathlib.Path, default=PATH_SOURCE)
  parser.add_argument("--verbose", action="store_true")
  args = parser.parse_args()

  try:
    headwords = load_headwords(args.entries)
    found = find_covered_headwords(args.source, set(headwords))
  except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as error:
    print(f"Error: {error}", file=sys.stderr)
    return 2

  missing = sorted(headwords.keys() - found)
  total = len(headwords)
  coverage = len(found) / total * 100 if total else 0.0
  print(f"YAML headwords (unique, including references): {total:,}")
  print(f"Found: {len(found):,}")
  print(f"Missing: {len(missing):,}")
  print(f"Coverage: {coverage:.2f}%")
  print("Matching ignores case and surrounding whitespace; spelling and punctuation must match.")
  print("Headword presence does not verify parts of speech, definitions, examples, forms or UK IPA.")

  if args.verbose and missing:
    print("\nMissing headwords:")
    for key in missing:
      print(" / ".join(sorted(headwords[key])))

  return 1 if missing else 0


if __name__ == "__main__":
  sys.exit(main())
