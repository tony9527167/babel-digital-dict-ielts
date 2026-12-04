"""Convert selected English or Simple English Wiktionary records into DDDF source files."""

import argparse
import glob
import json
import pathlib
import sys
import typing
import unicodedata

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

import data_sources.metadata
import data_sources.wiktionary.fetch
import data_sources.wiktionary.translations
import data_sources.wiktionary.vocabulary
import tools.paths
import tools.dddf_pos
import tools.merge_data_sources
import tools.vocabulary
import tools.timing

MAX_EXAMPLES_PER_SENSE = 2

SOURCE_ID = data_sources.metadata.SOURCE_ID_WIKTIONARY_SIMPLE

POS_ABBREVIATIONS = data_sources.wiktionary.vocabulary.POS_ABBREVIATIONS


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


def convert(word: str,
            records: list[dict[str, typing.Any]],
            existing: list[dict[str, typing.Any]],
            source_id: str = SOURCE_ID) -> dict:
  entry: dict[str, typing.Any] = {"headword": word, "source_ids": [source_id]}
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

    translated = data_sources.wiktionary.translations.collect(record)
    for index, original in enumerate(record.get("senses", [])):
      definition = data_sources.wiktionary.vocabulary.definition(original)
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

      sense = {"id": identifier, "definition": definition, "source_ids": [source_id]}
      examples = [{
          "text": item["text"].strip()
      } for item in original.get("examples", []) if isinstance(item.get("text"), str) and item["text"].strip()]
      if examples:
        sense["examples"] = examples
      labels = original.get("tags", [])
      if labels:
        sense["labels"] = list(dict.fromkeys(labels))

      if translated[index]:
        sense["translations"] = {"zh-CN": "；".join(translated[index])}

      group = groups.setdefault(part, {"part_of_speech": part, "senses": []})
      previous = next((item for item in group["senses"] if item["id"] == identifier), None)
      if previous and translated[index]:
        values = previous.setdefault("translations", {}).get("zh-CN", "").split("；")
        previous["translations"]["zh-CN"] = "；".join(
            dict.fromkeys(value for value in values + translated[index] if value))
      tools.merge_data_sources.merge_value(group["senses"], [sense], "senses")

    for sound in record.get("sounds", []):
      if sound.get("ipa") and {"UK", "Received-Pronunciation", "Standard-British"}.intersection(sound.get("tags", [])):
        entry.setdefault("ipa", sound["ipa"].strip("/[]"))

  for group in groups.values():
    for sense in group["senses"]:
      if "examples" in sense:
        sense["examples"] = sense["examples"][:MAX_EXAMPLES_PER_SENSE]

  if groups:
    entry["parts_of_speech"] = list(groups.values())
  return entry


def parse(source: pathlib.Path,
          inputs: list[str],
          output: pathlib.Path,
          edition: str | None = None) -> dict[str, typing.Any]:
  edition = edition or ("simple" if source.name.startswith("simple-") else "full")
  source_id = SOURCE_ID if edition == "simple" else data_sources.metadata.SOURCE_ID_WIKTIONARY
  vocabulary = load_vocabulary(inputs)
  selected: dict[str, list[dict]] = {}
  for record in data_sources.wiktionary.fetch.records(source, english_only=True):
    word = normalize(record["word"])

    if tools.vocabulary.exclude_headword(word):
      continue

    if record.get("lang_code") == "en" and word in vocabulary:
      selected.setdefault(word, []).append(record)

  # Reuse exported IDs when parsing the same snapshot again, including after a merge.
  for path in output.glob("words.*.yaml"):
    for entry in tools.merge_data_sources.load_document(path)["entries"]:
      if entry["headword"] in vocabulary:
        vocabulary[entry["headword"]].append(entry)

  pending = [
      item for records in selected.values() for record in records
      for item in data_sources.wiktionary.translations.unmatched(record)
  ]
  buckets: dict[str, list[dict]] = {}
  incomplete = []
  exported = 0
  for word, records in sorted(selected.items()):
    entry = convert(word, records, vocabulary[word], source_id)
    if "parts_of_speech" not in entry:
      incomplete.append(word)
      continue

    if any(not sense.get("examples") for part in entry["parts_of_speech"] for sense in part["senses"]):
      incomplete.append(word)
    buckets.setdefault(tools.merge_data_sources.headword_bucket(word), []).append(entry)
    exported += 1

  output.mkdir(parents=True, exist_ok=True)
  for bucket, entries in buckets.items():
    document = {
        "format": "DDDF",
        "version": 1,
        "language": "en",
        "sources": [dict(data_sources.metadata.SOURCES[source_id])],
        "entries": entries
    }
    if any(
        sense.get("translations") for entry in entries for part in entry["parts_of_speech"]
        for sense in part["senses"]):
      document["translations"] = ["zh-CN"]
    destination = output / f"words.{bucket}.yaml"
    destination.write_text(tools.merge_data_sources.render(document), encoding="utf-8", newline="\n")

  review_path = output / "unmatched-translations.jsonl"
  review_path.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in pending),
                         encoding="utf-8",
                         newline="\n")

  for path in output.glob("words.*.yaml"):
    if path.name not in {f"words.{bucket}.yaml" for bucket in buckets}:
      path.unlink()
  return {
      "requested": len(vocabulary),
      "found": len(selected),
      "exported": exported,
      "translated_senses": sum(
          bool(sense.get("translations")) for entries in buckets.values() for entry in entries
          for part in entry["parts_of_speech"] for sense in part["senses"]),
      "unmatched_translations": len(pending),
      "missing": sorted(vocabulary.keys() - selected.keys()),
      "incomplete": incomplete
  }


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--source", type=pathlib.Path, default=tools.paths.PATH_WIKTIONARY_SOURCE)
  parser.add_argument("--edition", choices=("simple", "full"), help="Override edition inferred from snapshot filename")
  parser.add_argument("--headwords-from", required=True, action="append", metavar="DDDF_PATH")
  parser.add_argument("--output", type=pathlib.Path, default=tools.paths.PATH_WIKTIONARY_ASSETS)
  args = parser.parse_args()

  try:
    arguments = (args.source, args.headwords_from, args.output)
    report = parse(*arguments, edition=args.edition) if args.edition else parse(*arguments)
  except (OSError, ValueError, KeyError, TypeError) as error:
    print(f"Error: {error}", file=sys.stderr)
    return 1

  for key, value in report.items():
    statistic = len(value) if isinstance(value, list) else value
    print(f"{key}: {statistic}", flush=True)
  return 0


if __name__ == "__main__":
  sys.exit(main())
