#!/usr/bin/env python3
# cSpell:ignore scalarstring
"""Merge DDDF YAML data sources into entries, preserving existing content and YAML style."""

import argparse
import copy
import glob
import io
import pathlib
import re
import sys
import collections.abc
import typing

import ruamel.yaml
import ruamel.yaml.comments
import ruamel.yaml.scalarstring

PATH_BASE = pathlib.Path(__file__).resolve().parent.parent
PATH_ENTRIES = PATH_BASE / "entries"
PATH_SOURCES = PATH_BASE / "data_sources"
CEFR_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
ENTITY_KEYS = {
    "entries": ("headword", ),
    "sources": ("id", ),
    "parts_of_speech": ("part_of_speech", ),
    "word_forms": ("form", "kind", "part_of_speech"),
    "senses": ("id", ),
    "examples": ("text", ),
}


def yaml_codec() -> ruamel.yaml.YAML:
  codec = ruamel.yaml.YAML()
  codec.preserve_quotes = True
  codec.indent(mapping=2, sequence=4, offset=2)
  codec.width = 100
  return codec


def normalize(label: str) -> str:
  return " ".join(label.replace("’", "'").replace("™", "").replace("®", "").split()).casefold()


def identity(value: typing.Any, field: str) -> typing.Any:
  if not isinstance(value, collections.abc.MutableMapping):
    return value

  keys = ENTITY_KEYS.get(field)
  if keys is None or any(key not in value for key in keys):
    return value

  return tuple(normalize(str(value[key])) if key == "headword" else value[key] for key in keys)


def merge_value(target: typing.Any, incoming: typing.Any, field: str = "") -> None:
  """Fill missing fields and merge identified entities; existing scalar values win."""
  if isinstance(target, collections.abc.MutableMapping) and isinstance(incoming, collections.abc.MutableMapping):
    for key, value in incoming.items():
      if key not in target:
        if key == "cefr" and "part_of_speech" in target and isinstance(target, ruamel.yaml.comments.CommentedMap):
          target.insert(list(target).index("part_of_speech") + 1, key, copy.deepcopy(value))
        else:
          target[key] = copy.deepcopy(value)
      elif key == "cefr" and value in CEFR_LEVELS and target[key] in CEFR_LEVELS:
        target[key] = min((target[key], value), key=CEFR_LEVELS.index)
      else:
        merge_value(target[key], value, key)

  elif isinstance(target, collections.abc.MutableSequence) and isinstance(incoming, collections.abc.MutableSequence):
    indexed = {identity(item, field): item for item in target if isinstance(identity(item, field), tuple)}

    for value in incoming:
      key = identity(value, field)
      match = indexed.get(key) if isinstance(key, tuple) else next(
          (item for item in target if identity(item, field) == key), None)

      if match is None:
        target.append(copy.deepcopy(value))
        if isinstance(key, tuple):
          indexed[key] = target[-1]
      else:
        merge_value(match, value, field)


def load_document(path: pathlib.Path) -> typing.Any:
  document = yaml_codec().load(path.read_text(encoding="utf-8"))
  if not isinstance(document, collections.abc.MutableMapping) or document.get("format") != "DDDF":
    raise ValueError(f"{path}: expected DDDF format")

  if document.get("version") != 1 or document.get("language", "en") != "en":
    raise ValueError(f"{path}: expected DDDF version 1, language en")

  if not isinstance(document.get("entries"), collections.abc.MutableSequence):
    raise ValueError(f"{path}: expected entries list")

  return document


def prepare_style(value: typing.Any) -> None:
  """Keep IPA quoted and CEFR immediately after its part of speech."""
  if isinstance(value, collections.abc.MutableMapping):
    if "ipa" in value:
      value["ipa"] = ruamel.yaml.scalarstring.DoubleQuotedScalarString(value["ipa"])

    if "cefr" in value and "part_of_speech" in value and isinstance(value, ruamel.yaml.comments.CommentedMap):
      level = value.pop("cefr")
      value.insert(list(value).index("part_of_speech") + 1, "cefr", level)

    for child in value.values():
      prepare_style(child)

  elif isinstance(value, collections.abc.MutableSequence):
    for child in value:
      prepare_style(child)


def render(document: typing.Any) -> str:
  prepare_style(document)
  stream = io.StringIO()
  yaml_codec().dump(document, stream)
  lines = stream.getvalue().splitlines()
  result: list[str] = []
  previous = ""
  scalar_indent: int | None = None

  for line in lines:
    indent = len(line) - len(line.lstrip())
    if scalar_indent is not None:
      if not line.strip() or indent > scalar_indent:
        result.append(line)
        continue

      scalar_indent = None

    if not line.strip():
      if result and result[-1]:
        result.append("")
      continue

    previous_indent = len(previous) - len(previous.lstrip())
    entity = re.match(r"\s*- (headword|id|form|part_of_speech|text):", line)
    completed_block = previous_indent > indent and not line.lstrip().startswith("-")

    if result and result[-1] and not previous.rstrip().endswith(":") and (entity or completed_block):
      result.append("")

    result.append(line)
    previous = line

    if re.search(r": [|>][-+0-9]*\s*(?:#.*)?$", line):
      scalar_indent = indent

  return "\n".join(result) + "\n"


def load_sources(paths: list[pathlib.Path]) -> typing.Any:
  combined = yaml_codec().load("format: DDDF\nversion: 1\nlanguage: en\nentries: []\n")
  expanded_paths = []
  print("Finding source YAML files...", file=sys.stderr, flush=True)

  for path in paths:
    if glob.has_magic(str(path)):
      matches = [pathlib.Path(match) for match in glob.glob(str(path), recursive=True)]
      if not matches:
        raise ValueError(f"No DDDF YAML source files match: {path}")

      expanded_paths.extend(matches)
    else:
      expanded_paths.append(path)

  files = sorted({
      file
      for path in expanded_paths
      for file in (list(path.rglob("*.yaml")) + list(path.rglob("*.yml")) if path.is_dir() else [path])
  })

  if not files:
    raise ValueError("No DDDF YAML source files found")

  print(f"Found {len(files)} source files.", file=sys.stderr, flush=True)

  for index, path in enumerate(files, start=1):
    print(f"Source [{index}/{len(files)}] Loading {path}", file=sys.stderr, flush=True)
    document = load_document(path)
    expanded = []

    for entry in document["entries"]:
      for label in str(entry["headword"]).split(","):
        clone = copy.deepcopy(entry)
        clone["headword"] = label.strip()

        if not clone["headword"]:
          continue

        expanded.append(clone)

    document["entries"] = expanded
    print(f"  Merging {len(expanded)} source entries...", file=sys.stderr, flush=True)
    merge_value(combined, document)
    print(f"  Combined entries: {len(combined['entries'])}", file=sys.stderr, flush=True)

  return combined


def merge_documents(target: typing.Any, source: typing.Any, letter: str) -> None:
  incoming = yaml_codec().load("entries: []\n")

  for key, value in source.items():
    if key != "entries":
      incoming[key] = copy.deepcopy(value)

  incoming["entries"] = [
      copy.deepcopy(entry) for entry in source["entries"] if normalize(entry["headword"])[0] == letter
  ]
  if not incoming["entries"]:
    return

  references = {normalize(entry["headword"]) for entry in target["entries"] if "ref" in entry}
  incoming["entries"] = [entry for entry in incoming["entries"] if normalize(entry["headword"]) not in references]
  existing = {normalize(entry["headword"]) for entry in target["entries"]}
  incoming["entries"] = [
      entry for entry in incoming["entries"] if "ref" not in entry or normalize(entry["headword"]) not in existing
  ]
  merge_value(target, incoming)
  target["entries"].sort(key=lambda entry: normalize(entry["headword"]))


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("sources",
                      nargs="*",
                      type=pathlib.Path,
                      help="DDDF YAML files, glob patterns or directories (recursive)")
  parser.add_argument("--entries", type=pathlib.Path, default=PATH_ENTRIES)
  parser.add_argument("--dry-run", action="store_true", help="Report changes without writing files")
  options = parser.parse_args()

  try:
    source = load_sources(options.sources or [PATH_SOURCES])
    pending = []
    letters = sorted({normalize(entry["headword"])[0] for entry in source["entries"]})
    print(f"Processing {len(letters)} letter files (dry run: {options.dry_run}).", file=sys.stderr, flush=True)

    for index, letter in enumerate(letters, start=1):
      if letter not in "abcdefghijklmnopqrstuvwxyz":
        raise ValueError(f"Unsupported headword initial: {letter!r}")

      path = options.entries / f"words.{letter}.yaml"
      print(f"Letter [{index}/{len(letters)}] Loading {path}", file=sys.stderr, flush=True)
      original = load_document(path) if path.exists() else yaml_codec().load(
          "format: DDDF\nversion: 1\nlanguage: en\nentries: []\n")
      print(f"  Merging entries for {letter}...", file=sys.stderr, flush=True)
      merged = copy.deepcopy(original)
      merge_documents(merged, source, letter)
      if merged != original:
        print("  Rendering updated YAML...", file=sys.stderr, flush=True)
        pending.append((path, render(merged)))
        print("  Update prepared.", file=sys.stderr, flush=True)
      else:
        print("  Unchanged.", file=sys.stderr, flush=True)

    if not options.dry_run:
      options.entries.mkdir(parents=True, exist_ok=True)

      for index, (path, text) in enumerate(pending, start=1):
        print(f"Writing [{index}/{len(pending)}] {path}", file=sys.stderr, flush=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    print(f"Files {'to update' if options.dry_run else 'updated'}: {len(pending)}")
    return 0
  except (ValueError, OSError) as error:
    parser.exit(1, f"{error}\n")


if __name__ == "__main__":
  sys.exit(main())
