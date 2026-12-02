#!/usr/bin/env python3
"""Convert DDDF YAML Source into Compact v1."""
import argparse
import os
import pathlib
import struct
import typing
import yaml
import msgpack

MAGIC = b"DDDC"
VERSION = 1
COMPRESSION_NONE = 0

# < => little-endian
# 4s => one 4-byte magic value
# 9I => nine unsigned 32-bit integers (40 bytes total).
HEADER = struct.Struct("<4s9I")

SEARCH_RECORD = struct.Struct("<3I")  # 12 bytes total
ENTRY_RECORD = struct.Struct("<2I")  # 8 bytes total

DEFAULT_LANGUAGE = "en"

PATH_BASE = pathlib.Path(__file__).resolve().parent.parent
PATH_SOURCE_DEFAULT = os.path.join(PATH_BASE, "entries")

MAX_FILE_SIZE_IN_BYTES = 2**32 - 1  # uint32 max value, 4 GB


def parse_arguments() -> argparse.Namespace:
  parser = argparse.ArgumentParser(description=__doc__)

  parser.add_argument("--src", type=pathlib.Path, default=PATH_SOURCE_DEFAULT, help="directory containing *.yaml files")

  parser.add_argument("--output",
                      type=pathlib.Path,
                      required=True,
                      help="output file path, such as path/to/my-dict.dddc")
  return parser.parse_args()


def load_docs(path_src: pathlib.Path) -> list[dict[str, typing.Any]]:
  if not path_src.is_dir():
    raise ValueError(f"Source path is not a directory: {path_src}")

  paths = sorted(path_src.glob("*.yaml"))
  if not paths:
    raise ValueError(f"No YAML files found in directory: {path_src}")

  docs: list[dict[str, typing.Any]] = []

  for file_path in paths:
    with file_path.open(encoding="utf-8") as f:
      doc = yaml.safe_load(f)

      if not isinstance(doc, dict):
        raise ValueError(f"{file_path}: expected a YAML mapping")

      if doc.get('format') != 'DDDF':
        raise ValueError(f"{file_path}: expected format DDDF")

      version = doc.get('version')
      if type(version) is not int or version != VERSION:
        raise ValueError(f"{file_path}: expected version {VERSION}")

      entries = doc.get('entries')
      if not isinstance(entries, list):
        raise ValueError(f"{file_path}: expected a list of entries")

      for idx, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
          raise ValueError(f"{file_path}: entry {idx} is not a YAML mapping")

        headword = entry.get('headword')
        if not isinstance(headword, str) or not headword.strip():
          raise ValueError(f"{file_path}: entry {idx} has invalid headword")

      docs.append(doc)

  return docs


def collect_entries(docs: list[dict[str, typing.Any]], ) -> tuple[list[dict[str, typing.Any]], dict[str, int]]:
  entries_by_headword: dict[str, dict[str, typing.Any]] = {}

  for doc in docs:
    for entry in doc["entries"]:
      headword = entry.get('headword')
      if headword in entries_by_headword:
        raise ValueError(f"Duplicate headword: {headword!r}")

      entries_by_headword[headword] = entry

  for headword, entry in entries_by_headword.items():
    if 'ref' not in entry:
      continue

    if set(entry) != {'headword', 'ref'}:
      raise ValueError(f"{headword!r}: references may contain only headword and ref")

    target = entry["ref"]
    if not isinstance(target, str) or not target:
      raise ValueError(f"{headword!r}: ref must be a non-empty string")

    if target == headword:
      raise ValueError(f"{headword!r}: self-reference is invalid")

    if target not in entries_by_headword:
      raise ValueError(f"{headword!r}: missing reference target {target!r}")

    if "ref" in entries_by_headword[target]:
      raise ValueError(f"{headword!r}: reference target {target!r} must be a full entry")

  full_entries = sorted((entry for entry in entries_by_headword.values() if "ref" not in entry),
                        key=lambda entry: entry["headword"].encode('utf-8'))

  entry_ids = {entry["headword"]: entry_id for entry_id, entry in enumerate(full_entries)}

  for headword, entry in entries_by_headword.items():
    if "ref" in entry:
      entry_ids[headword] = entry_ids[entry["ref"]]

  return full_entries, entry_ids


def build_search_idx(
    full_entries: list[dict[str, typing.Any]],
    entry_ids: dict[str, int],
) -> list[tuple[bytes, int]]:
  records: set[tuple[bytes, int]] = {(headword.lower().encode('utf-8'), entry_id)
                                     for headword, entry_id in entry_ids.items()}

  for entry_id, entry in enumerate(full_entries):
    word_forms = entry.get('word_forms', [])
    if not isinstance(word_forms, list):
      raise ValueError(f"{entry['headword']!r}: word_forms must be a list")

    for word_form in word_forms:
      if not isinstance(word_form, dict):
        raise ValueError(f"{entry['headword']!r}: each word form must be a mapping")

      form = word_form.get("form")
      if not isinstance(form, str) or not form.strip():
        raise ValueError(f"{entry['headword']!r}: word form needs a non-empty form")

      records.add((form.lower().encode("utf-8"), entry_id))

  return sorted(records, key=lambda record: (record[0], record[1]))


def encode_entries(full_entries: list[dict[str, typing.Any]]) -> list[bytes]:
  return [typing.cast(bytes, msgpack.packb(entry, use_bin_type=True)) for entry in full_entries]


def encode_metadata(docs: list[dict[str, typing.Any]]) -> bytes:
  meta = {
      "docs": [{
          "language": doc.get("language", DEFAULT_LANGUAGE),
          "translations": doc.get("translations", []),
          "sources": doc.get("sources", [])
      } for doc in docs]
  }

  return typing.cast(bytes, msgpack.packb(meta, use_bin_type=True))


def build_compact(encoded_metadata: bytes, search_idx: list[tuple[bytes, int]], encoded_entries: list[bytes]) -> bytes:
  metadata_offset = HEADER.size
  search_directory_offset = metadata_offset + len(encoded_metadata)
  search_keys_offset = search_directory_offset + \
      len(search_idx) * SEARCH_RECORD.size

  entry_directory_offset = (search_keys_offset + sum(len(key) for key, _ in search_idx))

  entry_data_offset = (entry_directory_offset + len(encoded_entries) * ENTRY_RECORD.size)

  file_size = entry_data_offset + sum(len(data) for data in encoded_entries)
  if file_size > MAX_FILE_SIZE_IN_BYTES:
    raise ValueError("File size exceeds maximum allowed")

  search_directory = bytearray()
  search_keys = bytearray()

  for key, entry_id in search_idx:
    key_offset = search_keys_offset + len(search_keys)
    search_directory.extend(SEARCH_RECORD.pack(key_offset, len(key), entry_id))
    search_keys.extend(key)

  entry_directory = bytearray()
  entry_data = bytearray()

  for data in encoded_entries:
    data_offset = entry_data_offset + len(entry_data)
    entry_directory.extend(ENTRY_RECORD.pack(data_offset, len(data)))
    entry_data.extend(data)

  header = HEADER.pack(
      MAGIC,
      VERSION,
      COMPRESSION_NONE,
      len(encoded_entries),
      len(search_idx),
      metadata_offset,
      search_directory_offset,
      search_keys_offset,
      entry_directory_offset,
      entry_data_offset,
  )
  return b"".join((
      header,
      encoded_metadata,
      search_directory,
      search_keys,
      entry_directory,
      entry_data,
  ))


def main() -> None:
  args = parse_arguments()

  path_src = pathlib.Path(args.src).resolve()
  path_output = pathlib.Path(args.output).resolve()
  print(f"Source: {path_src}")
  print(f"Output: {path_output}")

  docs = load_docs(path_src=path_src)
  doc_count = len(docs)
  entry_count = sum(len(doc.get('entries', [])) for doc in docs)
  print(f"Loaded files={doc_count} entries={entry_count}")

  full_entries, entry_ids = collect_entries(docs)
  ref_count = len(entry_ids) - len(full_entries)
  print(f"Full entries={len(full_entries)}, refs={ref_count}")

  search_idx = build_search_idx(full_entries=full_entries, entry_ids=entry_ids)
  search_idx_count = len(search_idx)
  print(f"Search indices={search_idx_count}")

  for key, entry_id in search_idx[:10]:
    headword = full_entries[entry_id]["headword"]
    print(f"  {key.decode('utf-8')}: {headword}")

  encoded_entries = encode_entries(full_entries)
  total_bytes = sum(len(data) for data in encoded_entries)
  largest_bytes = max((len(data) for data in encoded_entries), default=0)
  print(f"Encoded entries bytes={total_bytes}")
  print(f"  Largest entry bytes={largest_bytes}")

  encoded_metadata = encode_metadata(docs)
  print(f"Encoded metadata bytes={len(encoded_metadata)}")

  compact_data = build_compact(encoded_metadata=encoded_metadata,
                               search_idx=search_idx,
                               encoded_entries=encoded_entries)
  compact_data_bytes = len(compact_data)
  print(f"Compact data bytes={compact_data_bytes}")

  path_output.parent.mkdir(parents=True, exist_ok=True)
  written_bytes = path_output.write_bytes(compact_data)
  print(f"Written bytes={written_bytes}")
  print(f"Output = {path_output}")


if __name__ == "__main__":
  main()
