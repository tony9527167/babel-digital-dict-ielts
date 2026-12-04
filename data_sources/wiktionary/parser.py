# cSpell:ignore intj
"""Convert selected Simple English Wiktionary records into DDDF source files."""

import argparse
import collections.abc
import glob
import pathlib
import sys
import typing
import unicodedata

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

import data_sources.wiktionary.fetch
import tools.dddf_pos
import tools.merge_data_sources
import tools.timing

EXCLUDE_HEADWORD: collections.abc.Callable[[str], bool] = lambda w: len(w) < 2

SOURCE_ID = "wiktionary-simple"
MAX_EXAMPLES_PER_SENSE = 2

SOURCE = {
    "id": SOURCE_ID,
    "name": "Simple English Wiktionary",
    "url": "https://simple.wiktionary.org/",
    "license": "CC-BY-SA and GFDL",
}

POS_ABBREVIATIONS = {
    "noun": tools.dddf_pos.POS_NOUN,
    "verb": tools.dddf_pos.POS_VERB,
    "adj": tools.dddf_pos.POS_ADJECTIVE,
    "adv": tools.dddf_pos.POS_ADVERB,
    "name": tools.dddf_pos.POS_NOUN,
    "pron": tools.dddf_pos.POS_PRONOUN,
    "det": tools.dddf_pos.POS_DETERMINER,
    "prep": tools.dddf_pos.POS_PREPOSITION,
    "conj": tools.dddf_pos.POS_CONJUNCTION,
    "intj": tools.dddf_pos.POS_EXCLAMATION,
    "num": tools.dddf_pos.POS_NUMBER,
    "article": tools.dddf_pos.POS_ARTICLE,
}


def normalize(word: str) -> str:
  return unicodedata.normalize("NFC", word.strip())


def input_files(inputs: list[str]) -> list[pathlib.Path]:
  files: set[pathlib.Path] = set()
  for value in inputs:
    path = pathlib.Path(value)
    matches = sorted(path.rglob("*.yaml")) + sorted(path.rglob("*.yml")) if path.is_dir() else [
        pathlib.Path(match) for match in glob.glob(value)
    ]
    if not matches and not path.is_dir():
      raise ValueError(f"No DDDF files match: {value}")
    files.update(matches)

  if not files:
    raise ValueError("No DDDF files found in the supplied inputs")

  return sorted(files)


@tools.timing.time_it
def load_vocabulary(inputs: list[str]) -> dict[str, list[dict[str, typing.Any]]]:
  vocabulary: dict[str, list[dict[str, typing.Any]]] = {}
  for path in input_files(inputs):
    for entry in tools.merge_data_sources.load_document(path)["entries"]:
      for field in ("headword", "ref"):
        if field in entry:
          vocabulary.setdefault(normalize(entry[field]), []).append(entry)
  return vocabulary


def sense_identity(part: str, definition: str) -> tuple[str, str]:
  return part, " ".join(definition.split())


def convert(word: str, records: list[dict[str, typing.Any]], existing: list[dict[str, typing.Any]]) -> dict:
  entry: dict[str, typing.Any] = {"headword": word, "source_ids": [SOURCE_ID]}
  if any(old.get("headword") == word and "ref" in old for old in existing):
    return entry

  known = {}
  used = set()
  for old in existing:
    for part in old.get("parts_of_speech", []):
      for sense in part.get("senses", []):
        if not sense.get("id"):
          continue
        used.add(sense["id"])
        if not sense.get("definition"):
          continue
        known[sense_identity(part["part_of_speech"], sense["definition"])] = sense["id"]

  groups: dict[str, dict] = {}
  next_number = 1
  for record in records:
    abbreviation = POS_ABBREVIATIONS.get(record.get("pos", ""))
    if abbreviation is None:
      continue

    part = tools.dddf_pos.PARTS_OF_SPEECH[abbreviation]

    for original in record.get("senses", []):
      glosses = original.get("glosses", [])
      definition = " ".join(text.strip() for text in glosses if isinstance(text, str) and text.strip())
      if not definition:
        continue

      identity = sense_identity(part, definition)
      identifier = known.get(identity)
      if identifier is None:
        while f"{word}.{next_number}" in used:
          next_number += 1
        identifier = f"{word}.{next_number}"
        used.add(identifier)
        known[identity] = identifier

      sense = {"id": identifier, "definition": definition, "source_ids": [SOURCE_ID]}
      examples = [{
          "text": item["text"].strip()
      } for item in original.get("examples", []) if isinstance(item.get("text"), str) and item["text"].strip()]
      if examples:
        sense["examples"] = examples
      labels = original.get("tags", [])
      if labels:
        sense["labels"] = list(dict.fromkeys(labels))

      group = groups.setdefault(part, {"part_of_speech": part, "senses": []})
      tools.merge_data_sources.merge_value(group["senses"], [sense], "senses")

    for sound in record.get("sounds", []):
      if sound.get("ipa") and "UK" in sound.get("tags", []):
        entry.setdefault("ipa", sound["ipa"].strip("/[]"))

  for group in groups.values():
    for sense in group["senses"]:
      if "examples" in sense:
        sense["examples"] = sense["examples"][:MAX_EXAMPLES_PER_SENSE]

  if groups:
    entry["parts_of_speech"] = list(groups.values())
  return entry


def parse(source: pathlib.Path, inputs: list[str], output: pathlib.Path) -> dict[str, typing.Any]:
  vocabulary = load_vocabulary(inputs)
  selected: dict[str, list[dict]] = {}
  for record in data_sources.wiktionary.fetch.records(source):
    word = normalize(record["word"])

    if EXCLUDE_HEADWORD(word):
      continue

    if record.get("lang_code") == "en" and word in vocabulary:
      selected.setdefault(word, []).append(record)

  # Reuse exported IDs when parsing the same snapshot again, including after a merge.
  for path in output.glob("words.*.yaml"):
    for entry in tools.merge_data_sources.load_document(path)["entries"]:
      if entry["headword"] in vocabulary:
        vocabulary[entry["headword"]].append(entry)

  buckets: dict[str, list[dict]] = {}
  incomplete = []
  exported = 0
  for word, records in sorted(selected.items()):
    entry = convert(word, records, vocabulary[word])
    if "parts_of_speech" not in entry:
      incomplete.append(word)
      continue

    if any(not sense.get("examples") for part in entry["parts_of_speech"] for sense in part["senses"]):
      incomplete.append(word)
    buckets.setdefault(tools.merge_data_sources.headword_bucket(word), []).append(entry)
    exported += 1

  output.mkdir(parents=True, exist_ok=True)
  for bucket, entries in buckets.items():
    document = {"format": "DDDF", "version": 1, "language": "en", "sources": [dict(SOURCE)], "entries": entries}
    destination = output / f"words.{bucket}.yaml"
    destination.write_text(tools.merge_data_sources.render(document), encoding="utf-8", newline="\n")

  for path in output.glob("words.*.yaml"):
    if path.name not in {f"words.{bucket}.yaml" for bucket in buckets}:
      path.unlink()
  return {
      "requested": len(vocabulary),
      "found": len(selected),
      "exported": exported,
      "missing": sorted(vocabulary.keys() - selected.keys()),
      "incomplete": incomplete
  }


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--source",
                      type=pathlib.Path,
                      default=data_sources.wiktionary.fetch.PATH_ASSETS / "simple-extract.jsonl")
  parser.add_argument("--headwords-from", required=True, action="append", metavar="DDDF_PATH")
  parser.add_argument("--output", type=pathlib.Path)
  args = parser.parse_args()

  try:
    report = parse(args.source, args.headwords_from, args.output or args.source.parent)
  except (OSError, ValueError, KeyError, TypeError) as error:
    print(f"Error: {error}", file=sys.stderr)
    return 1

  for key, value in report.items():
    statistic = len(value) if isinstance(value, list) else value
    print(f"{key}: {statistic}", flush=True)
  return 0


if __name__ == "__main__":
  sys.exit(main())
