#!/usr/bin/env python3
"""Query build/output.dddc by exact word or prefix."""
import argparse
import datetime
import os
import pathlib
import sys
import dataclasses
import typing

import msgpack

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import tools.dddf_pos
import tools.paths
import tools.dddc

PATH_DICTIONARY = tools.paths.PATH_BUILD_OUTPUT
MAX_RESULTS = 10
POS_ABBREVIATIONS = {
    "adjective": tools.dddf_pos.POS_ADJECTIVE,
    "adverb": tools.dddf_pos.POS_ADVERB,
    "noun": tools.dddf_pos.POS_NOUN,
    "preposition": tools.dddf_pos.POS_PREPOSITION,
    "verb": tools.dddf_pos.POS_VERB,
}


@dataclasses.dataclass
class Dictionary:
  data: bytes
  search_records: list[tuple[bytes, int]]
  entry_records: list[tuple[int, int]]
  metadata: dict[str, typing.Any] = dataclasses.field(default_factory=dict)

  def entry(self, entry_id: int) -> dict[str, typing.Any]:
    offset, size = self.entry_records[entry_id]
    entry = msgpack.unpackb(self.data[offset:offset + size], raw=False)
    if not isinstance(entry, dict):
      raise ValueError("Invalid entry: expected a mapping")

    return entry


def load_dictionary(path: pathlib.Path) -> Dictionary:
  data = path.read_bytes()
  if len(data) < tools.dddc.HEADER.size:
    raise ValueError("Truncated Compact v1 header")

  (magic, version, compression, entry_count, search_count, metadata_offset, search_offset, keys_offset, entries_offset,
   data_offset) = tools.dddc.HEADER.unpack_from(data)
  if magic != tools.dddc.MAGIC or version != tools.dddc.VERSION or compression != tools.dddc.COMPRESSION_NONE:
    raise ValueError("Expected an uncompressed DDDC Compact v1 file")

  if not (tools.dddc.HEADER.size == metadata_offset <= search_offset <= keys_offset <= entries_offset <= data_offset <=
          len(data)):
    raise ValueError("Invalid section offsets")

  if (search_offset + search_count * tools.dddc.SEARCH_RECORD.size != keys_offset
      or entries_offset + entry_count * tools.dddc.ENTRY_RECORD.size != data_offset):
    raise ValueError("Invalid directory sizes")

  metadata = msgpack.unpackb(data[metadata_offset:search_offset], raw=False)
  if not isinstance(metadata, dict):
    raise ValueError("Invalid metadata: expected a mapping")

  search_records: list[tuple[bytes, int]] = []

  for index in range(search_count):
    offset, size, entry_id = tools.dddc.SEARCH_RECORD.unpack_from(data,
                                                                  search_offset + index * tools.dddc.SEARCH_RECORD.size)
    if not (keys_offset <= offset <= offset + size <= entries_offset) or entry_id >= entry_count:
      raise ValueError("Invalid search record")

    search_records.append((data[offset:offset + size], entry_id))

  entry_records: list[tuple[int, int]] = []

  for index in range(entry_count):
    offset, size = tools.dddc.ENTRY_RECORD.unpack_from(data, entries_offset + index * tools.dddc.ENTRY_RECORD.size)
    if not data_offset <= offset <= offset + size <= len(data):
      raise ValueError("Invalid entry record")

    entry_records.append((offset, size))

  return Dictionary(data, search_records, entry_records, metadata)


def find_matches(dictionary: Dictionary, query: str) -> tuple[list[int], bool]:
  key = query.lower().encode("utf-8")
  matches = [(word, entry_id) for word, entry_id in dictionary.search_records if word.startswith(key)]
  exact_ids = list(dict.fromkeys(entry_id for word, entry_id in matches if word == key))
  if exact_ids:
    return exact_ids, True

  return list(dict.fromkeys(entry_id for _, entry_id in matches)), False


def senses(entry: dict[str, typing.Any]) -> typing.Iterator[tuple[str, dict[str, typing.Any]]]:
  for part in entry.get("parts_of_speech", []):
    for sense in part.get("senses") or [{}]:
      yield part["part_of_speech"], sense


def print_entry(entry: dict[str, typing.Any], detailed: bool) -> None:
  chunks = [entry["headword"]]
  if detailed and entry.get("ipa"):
    chunks.append(entry["ipa"])

  levels = list(dict.fromkeys(part["cefr"] for part in entry.get("parts_of_speech", []) if part.get("cefr")))
  if detailed and levels:
    chunks.append(", ".join(levels))

  print("\n" + "  |  ".join(chunks))

  for index, (pos, sense) in enumerate(senses(entry)):
    if not detailed and index == 3:
      break

    pos = POS_ABBREVIATIONS.get(pos, pos)
    definition = sense.get("definition", "")
    print(f"  {pos} {definition}".rstrip())
    if not detailed:
      continue

    indent = " " * (len(pos) + 4)
    translation = sense.get("translations", {}).get("zh-CN")
    if translation:
      print(f"{indent}{translation}")

    for example in sense.get("examples", []):
      print(f"{indent}{example['text']}")
      translation = example.get("translations", {}).get("zh-CN")
      if translation:
        print(f"{indent}{translation} ")

    print("")


def print_info(dictionary: Dictionary, path: pathlib.Path) -> None:
  print(f"Dictionary: {path}")
  print(f"Entries: {len(dictionary.entry_records)}")
  built_at = dictionary.metadata.get("built_at")
  if built_at is None:
    print("Built at: unknown")
    return

  if type(built_at) is not int:
    raise ValueError("Invalid built_at: expected an integer Unix timestamp")

  timestamp = datetime.datetime.fromtimestamp(built_at, datetime.timezone.utc)
  print(f"Built at: {timestamp:%Y-%m-%d %H:%M UTC}")

  st = os.stat(path)
  size_in_human = f"{st.st_size / (1024 * 1024):.2f}"
  print(f"Size: {size_in_human} MB")


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--info", action="store_true", help="show dictionary path, entry count and build time")
  parser.add_argument("word", nargs="?", help="exact word or word prefix (case-insensitive)")
  args = parser.parse_args()
  query = args.word.strip() if args.word is not None else ""
  if not query and not args.info:
    parser.error("word must not be empty")

  try:
    dictionary = load_dictionary(PATH_DICTIONARY)
    if args.info:
      print_info(dictionary, path=PATH_DICTIONARY)
      if not query:
        return 0

    entry_ids, detailed = find_matches(dictionary, query)
    if not entry_ids:
      print(f"No matches for {query!r}.", file=sys.stderr)
      return 1

    for entry_id in entry_ids[:MAX_RESULTS]:
      print_entry(dictionary.entry(entry_id), detailed)

  except FileNotFoundError:
    print(f"Error: Dictionary file not found: {PATH_DICTIONARY}", file=sys.stderr)
    return 1

  except (OSError, OverflowError, ValueError, KeyError, TypeError, msgpack.UnpackException) as error:
    print(f"Error: {error}", file=sys.stderr)
    return 1

  return 0


if __name__ == "__main__":
  sys.exit(main())
