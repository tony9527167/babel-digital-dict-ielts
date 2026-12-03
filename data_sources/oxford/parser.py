"""Parse downloaded Oxford vocabulary, AWL and topic HTML into JSON and DDDF YAML."""

import argparse
import collections
import copy
import json
import pathlib
import sys
import typing

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

import data_sources.metadata
import data_sources.oxford.wordlist
import data_sources.oxford.cefr
import data_sources.oxford.headwords
import data_sources.oxford.vocabulary
import data_sources.oxford.awl
import data_sources.oxford.topics
import tools.merge_data_sources

PATH_BASE = pathlib.Path(__file__).resolve().parent
PATH_ASSETS = PATH_BASE / "assets"

OXFORD_SOURCE = data_sources.metadata.SOURCES["oxford"]

BLACKLISTED_HEADWORDS = frozenset({"18"})


def is_excluded_headword(headword: str) -> bool:
  """Exclude blacklisted words and bound forms such as suffixes."""
  return headword in BLACKLISTED_HEADWORDS or headword.startswith("-")


def vocabulary_list_for_path(path: pathlib.Path) -> str | None:
  """Identify the actual imported list without inferring overlapping membership."""
  if path.name in data_sources.oxford.wordlist.HTML_LISTS:
    return None

  if "Oxford-AWL-" in path.name:
    return "oxford-awl"

  if "Oxford-Topic-" in path.name or data_sources.oxford.topics.HIERARCHY_FILENAME.fullmatch(path.name):
    return None

  raise ValueError(f"Unsupported Oxford vocabulary list filename: {path.name}")


def build_source(entries: list[data_sources.oxford.cefr.Entry],
                 vocabulary_list: str | None = None) -> dict[str, typing.Any]:
  """Merge source records into DDDF entries without inventing missing content."""
  words: dict[str, dict[str, typing.Any]] = {}

  for entry in entries:
    entry = copy.deepcopy(entry)
    entry["headword"] = data_sources.oxford.headwords.remove_trademarks(entry["headword"])
    if is_excluded_headword(entry["headword"]):
      continue

    if entry.get("topics"):
      word = words.setdefault(entry["headword"], {"headword": entry["headword"], "source_ids": [OXFORD_SOURCE["id"]]})
      topics = word.setdefault("topics", [])
      topics.extend(topic for topic in entry.get("topics", []) if topic not in topics)
      if not entry["pos"]:
        continue

    if not entry["pos"]:
      for headword in data_sources.oxford.headwords.expand_phrase_headwords(entry["headword"]):
        if is_excluded_headword(headword):
          continue

        word = words.setdefault(headword, {"headword": headword, "source_ids": [OXFORD_SOURCE["id"]]})
        for field in ("uk_ipa_url", "us_ipa_url"):
          url = entry.get(field)
          if url:
            word.setdefault(field, url)

        if entry.get("vocabulary_lists"):
          memberships = word.setdefault("vocabulary_lists", [])
          memberships.extend(identifier for identifier in entry.get("vocabulary_lists", []) if identifier not in memberships)
      continue

    word = words.setdefault(entry["headword"], {"headword": entry["headword"], "source_ids": [OXFORD_SOURCE["id"]]})
    for field in ("uk_ipa_url", "us_ipa_url"):
      url = entry.get(field)
      if url:
        word.setdefault(field, url)

    if entry.get("vocabulary_lists"):
      memberships = word.setdefault("vocabulary_lists", [])
      memberships.extend(identifier for identifier in entry.get("vocabulary_lists", []) if identifier not in memberships)

    parts = word.setdefault("parts_of_speech", [])

    for abbreviation in entry["pos"]:
      name = data_sources.oxford.vocabulary.POS_NAMES[abbreviation]
      part: dict[str, typing.Any] | None = next((part for part in parts if part["part_of_speech"] == name), None)
      if part is None:
        part = {"part_of_speech": name}
        if entry["level"] is not None:
          part["cefr"] = entry["level"]

        parts.append(part)
      elif entry["level"] is not None and ("cefr" not in part or data_sources.oxford.vocabulary.CEFR_LEVELS.index(
          entry["level"]) < data_sources.oxford.vocabulary.CEFR_LEVELS.index(part["cefr"])):
        part["cefr"] = entry["level"]

      if entry["gloss"]:
        senses = part.setdefault("senses", [])
        if not any(sense["definition"] == entry["gloss"] for sense in senses):
          senses.append({"definition": entry["gloss"], "source_ids": [OXFORD_SOURCE["id"]]})

  for word in words.values():
    if vocabulary_list is not None:
      word["vocabulary_lists"] = [vocabulary_list]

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
  return tools.merge_data_sources.render(document)


def write_results(path: pathlib.Path, entries: list[data_sources.oxford.cefr.Entry]) -> None:
  entries = copy.deepcopy(entries)
  for entry in entries:
    entry["headword"] = data_sources.oxford.headwords.remove_trademarks(entry["headword"])

  entries = [entry for entry in entries if not is_excluded_headword(entry["headword"])]
  document = build_source(entries, vocabulary_list_for_path(path))
  path.with_suffix(".json").write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8",
                                       newline="\n")
  path.with_suffix(".yaml").write_text(render_source(document), encoding="utf-8", newline="\n")


def main() -> int:
  arguments = argparse.ArgumentParser(description=__doc__)
  arguments.add_argument(
      "paths",
      nargs="*",
      type=pathlib.Path,
      help="HTML files or directories (default: assets directory)",
  )
  arguments.add_argument("--phrase-list", action="store_true", help="Include the Oxford Phrase List")
  arguments.add_argument("--opal", action="store_true", help="Include Oxford OPAL words and phrases")
  arguments.add_argument("--awl", action="store_true", help="Include the Oxford Academic Word List")

  arguments.add_argument(
      "--all",
      action="store_true",
      help="Include the Oxford Phrase List, Oxford OPAL words and phrases and the Oxford Academic Word List",
  )

  options = arguments.parse_args()

  if options.all:
    options.phrase_list = True
    options.opal = True
    options.awl = True

  paths = sorted({
      input_path
      for path in options.paths or [PATH_ASSETS]
      for input_path in (
          #
          [path / filename for filename in data_sources.oxford.wordlist.HTML_LISTS if (path / filename).is_file()] +
          #
          list(path.glob("*Oxford-AWL-*.html")) +
          #
          list(path.glob("topic.*.*.html")) + list(path.glob("*.topic.*.*.html")) +
          list(path.glob("*Oxford-Topic-*.html"))
          #
          if path.is_dir() else [path])
  })
  if not paths:
    arguments.error("No Oxford vocabulary HTML files found")

  optional_lists = (
      ("opal.html", options.opal),
      ("oxford-phrase-list.html", options.phrase_list),
      ("Oxford-AWL-", options.awl),
  )
  paths = [path for path in paths if all(enabled or marker not in path.name for marker, enabled in optional_lists)]

  try:
    for path in paths:
      if path.name in data_sources.oxford.wordlist.HTML_LISTS:
        entries = data_sources.oxford.wordlist.parse_wordlist(path)
      elif path.suffix.lower() == ".html":
        entries = (data_sources.oxford.topics.parse_topic(path)
                   if "Oxford-Topic-" in path.name or data_sources.oxford.topics.HIERARCHY_FILENAME.fullmatch(path.name)
                   else data_sources.oxford.awl.parse_awl(path))
      else:
        raise ValueError(f"Input file must be Oxford vocabulary HTML: {path}")

      if not entries:
        raise ValueError(f"No entries found in {path}")

      write_results(path, entries)
      print(f"{path.name}: {len(entries)} rows, {len({entry['headword'] for entry in entries})} unique headwords")
      levels = collections.Counter(entry["level"] for entry in entries if entry["level"] is not None)
      if levels:
        print("  " + " ".join(f"{level}={levels[level]}"
                              for level in data_sources.oxford.vocabulary.CEFR_LEVELS) + "\n")

  except (OSError, ValueError) as error:
    arguments.exit(1, f"Error: {error}\n")

  return 0


if __name__ == "__main__":
  sys.exit(main())
