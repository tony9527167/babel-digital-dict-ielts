#!/usr/bin/env python3
"""Compare dictionary and Oxford word counts and exclusive headwords."""

import argparse
import json
import pathlib
import re
import sys
import dataclasses

import yaml

PATH_BASE = pathlib.Path(__file__).resolve().parent.parent

if not __package__:
  sys.path.insert(0, str(PATH_BASE))

import tools.timing

# The Oxford PDFs print trade marks and typographic apostrophes that entries spell plainly.
TRADE_MARKS = str.maketrans("", "", "\u2122\u00ae")
# A part of speech sometimes survives in the headword, as in "per cent noun.,".
TRAILING_POS = re.compile(r"\s+(?:indefinite article|definite article|infinitive marker|auxiliary v|modal v|"
                          r"phrasal v|noun|adjective|adverb|verb|preposition|pronoun|conjunction|determiner|"
                          r"number|exclam|pron|prep|conj|adj|adv|det|n|v)\.$")

PATH_OXFORD_SOURCE = PATH_BASE / "data_sources" / "oxford" / "assets"
PATH_ENTRIES = PATH_BASE / "entries"


def normalize_headword(headword: str) -> str:
  headword = " ".join(headword.replace("\u2019", "'").translate(TRADE_MARKS).split())
  return TRAILING_POS.sub("", headword).casefold()


@dataclasses.dataclass
class Vocabulary:
  words: list[set[str]] = dataclasses.field(default_factory=list)
  headwords: set[str] = dataclasses.field(default_factory=set)

  def summary(self, other: "Vocabulary") -> dict[str, int]:
    return {
        "words": len(self.words),
        "headwords": len(self.headwords),
        "exclusive_words": sum(not (word & other.headwords) for word in self.words),
        "exclusive_headwords": len(self.headwords - other.headwords),
    }


@tools.timing.time_it
def load_dictionary_vocabulary(directory: pathlib.Path) -> Vocabulary:
  paths = sorted(directory.glob("words.*.yaml"))
  if not paths:
    raise ValueError(f"No words.*.yaml files found in {directory}")

  vocabulary = Vocabulary()

  for path in paths:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))

    for entry in document["entries"]:
      headword = normalize_headword(entry["headword"])
      vocabulary.headwords.add(headword)
      if "ref" not in entry:
        vocabulary.words.append({headword})

  return vocabulary


@tools.timing.time_it
def load_oxford_vocabulary(path: pathlib.Path) -> Vocabulary:
  entries = json.loads(path.read_text(encoding="utf-8"))
  # Oxford combines alternatives such as "a, an" in one source record.
  words = [{normalize_headword(word) for word in entry["headword"].split(",") if word.strip()} for entry in entries]
  return Vocabulary(words=words, headwords={headword for word in words for headword in word})


def check_coverage(entries_directory: pathlib.Path, oxford_directory: pathlib.Path) -> dict:
  dictionary = load_dictionary_vocabulary(entries_directory)
  paths = sorted(oxford_directory.glob("*.json"))
  if not paths:
    raise ValueError(f"No Oxford JSON files found in {oxford_directory}")

  sources = []
  oxford = Vocabulary()

  for path in paths:
    vocabulary = load_oxford_vocabulary(path)
    headwords = vocabulary.headwords
    oxford.words.extend(vocabulary.words)
    oxford.headwords.update(headwords)
    sources.append({
        "file": path.name,
        **vocabulary.summary(dictionary),
        "total": len(headwords),
        "found": len(headwords & dictionary.headwords),
        "missing": sorted(headwords - dictionary.headwords),
    })

  return {
      "dictionary": dictionary.summary(oxford),
      "oxford": oxford.summary(dictionary),
      "dictionary_only": sorted(dictionary.headwords - oxford.headwords),
      "dictionary_headwords": len(dictionary.headwords),
      "sources": sources,
      "total": len(oxford.headwords),
      "found": len(oxford.headwords & dictionary.headwords),
      "missing": sorted(oxford.headwords - dictionary.headwords),
  }


def main() -> None:
  sys.stdout.reconfigure(encoding="utf-8")
  arguments = argparse.ArgumentParser(description=__doc__)
  arguments.add_argument("--entries", type=pathlib.Path, default=PATH_ENTRIES)
  arguments.add_argument("--oxford", type=pathlib.Path, default=PATH_OXFORD_SOURCE)
  arguments.add_argument("--json", action="store_true", help="Print the full report as JSON")
  arguments.add_argument("--verbose", action="store_true", help="Print headwords exclusive to either side")
  options = arguments.parse_args()

  try:
    report = check_coverage(options.entries, options.oxford)
  except (ValueError, OSError, KeyError, TypeError) as error:
    arguments.error(str(error))

  if options.json:
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return

  print("")

  for name, key in [("YAML", "dictionary"), ("Oxford", "oxford")]:
    counts = report[key]
    print(f"{name}: {counts['words']} words, {counts['headwords']} headwords; "
          f"exclusive: {counts['exclusive_words']} words, {counts['exclusive_headwords']} headwords")

  print("Words: YAML full entries (excluding ref); Oxford source records (including duplicates).")
  print("Headwords: distinct normalised labels; Oxford comma-separated alternatives are split.")
  print("An exclusive word has no headword present in the other vocabulary. \n")

  for source in report["sources"]:
    print(f"{source['file']}: {source['words']} words, {source['total']} headwords, "
          f"{source['found']} found, {len(source['missing'])} missing")

  print(f"Overall: {report['total']} unique Oxford headwords, "
        f"{report['found']} found, {len(report['missing'])} missing")

  if options.verbose:
    print("\nYAML-only headwords:")
    print("\n".join(report["dictionary_only"]))
    print("\nOxford-only headwords:")
    print("\n".join(report["missing"]))


if __name__ == "__main__":
  main()
