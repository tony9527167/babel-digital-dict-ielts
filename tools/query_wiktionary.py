#!/usr/bin/env python3
"""Query the Simple English Wiktionary JSONL by exact word or prefix."""

import argparse
import pathlib
import sys
import typing

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import data_sources.wiktionary.fetch
import data_sources.wiktionary.parser
import tools.querier

PATH_SOURCE = data_sources.wiktionary.fetch.PATH_ASSETS / "simple-extract.jsonl"


def find_matches(path: pathlib.Path, query: str) -> tuple[list[dict[str, typing.Any]], bool]:
  key = query.lower()
  matches: dict[str, dict[str, typing.Any]] = {}
  for record in data_sources.wiktionary.fetch.records(path):
    word = record["word"]
    if record.get("lang_code") != "en" or not word.lower().startswith(key):
      continue

    entry = matches.setdefault(word, {"headword": word, "parts_of_speech": []})
    sounds = [sound for sound in record.get("sounds", []) if sound.get("ipa")]
    sounds.sort(key=lambda sound: "UK" not in sound.get("tags", []))
    if sounds and ("ipa" not in entry or "UK" in sounds[0].get("tags", [])):
      entry["ipa"] = sounds[0]["ipa"].strip("/[]")

    senses = []
    for original in record.get("senses", []):
      definition = " ".join(text.strip() for text in original.get("glosses", []) if text.strip())
      if definition:
        senses.append({"definition": definition, "examples": original.get("examples", [])})

    pos = record.get("pos", "")
    abbreviation = data_sources.wiktionary.parser.POS_ABBREVIATIONS.get(pos, pos)
    entry["parts_of_speech"].append({"part_of_speech": abbreviation, "senses": senses})

  exact = [entry for word, entry in matches.items() if word.lower() == key]
  if exact:
    return exact, True

  return [matches[word] for word in sorted(matches, key=lambda word: (word.lower(), word))], False


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("word", help="exact word or word prefix (case-insensitive)")
  parser.add_argument("--source", type=pathlib.Path, default=PATH_SOURCE, help="Wiktionary JSONL file")
  args = parser.parse_args()
  query = args.word.strip()
  if not query:
    parser.error("word must not be empty")

  try:
    entries, detailed = find_matches(args.source, query)
    if not entries:
      print(f"No matches for {query!r}.", file=sys.stderr)
      return 1

    for entry in entries[:tools.querier.MAX_RESULTS]:
      tools.querier.print_entry(entry, detailed)

  except (OSError, ValueError, KeyError, TypeError) as error:
    print(f"Error: {error}", file=sys.stderr)
    return 1

  return 0


if __name__ == "__main__":
  sys.exit(main())
