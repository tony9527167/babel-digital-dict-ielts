# cSpell:ignore wiktextract
"""Download validated English and Simple English Wiktionary JSONL snapshots."""

import argparse
import collections.abc
import gzip
import json
import pathlib
import sys
import typing
import urllib.request

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

import data_sources.downloads
import tools.paths

URL_SIMPLE_ENGLISH = "https://kaikki.org/dictionary/downloads/simple/simple-extract.jsonl"
URL_ENGLISH = "https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz"
PATH_FULL_SOURCE = tools.paths.PATH_WIKTIONARY_ASSETS / "full" / "raw-wiktextract-data.jsonl.gz"
PATH_ASSETS = tools.paths.PATH_WIKTIONARY_ASSETS


def records(path: pathlib.Path, *, english_only: bool = False) -> collections.abc.Iterator[dict[str, typing.Any]]:
  """Stream word records, skipping whitespace entries and hard redirects."""
  with path.open("rb") as probe:
    compressed = probe.read(2) == b"\x1f\x8b"
  source_file = gzip.open(path, "rt", encoding="utf-8") if compressed else path.open(encoding="utf-8")
  with source_file as source:
    for number, line in enumerate(source, 1):
      if not line.strip():
        continue

      try:
        record = json.loads(line)
        if not isinstance(record, dict):
          raise ValueError("expected a JSON object")
        if record.get("pos") == "hard-redirect" and record.get("title") and record.get("redirect"):
          continue
        if english_only and record.get("lang_code") != "en":
          continue
        if not isinstance(record.get("word"), str) or not record["word"]:
          raise ValueError("expected a non-empty word")
        # Wiktionary has real entries for spaces (Unsupported titles/Space).
        if not record["word"].strip():
          continue
        yield record
      except ValueError as error:
        raise ValueError(f"{path}:{number}: {error}") from error


def download(destination: pathlib.Path, url: str = URL_SIMPLE_ENGLISH) -> bool:
  if destination.exists():
    print(f"Skipped existing snapshot: {destination}", flush=True)
    return False

  destination.parent.mkdir(parents=True, exist_ok=True)
  with data_sources.downloads.snapshot(destination) as temporary_path:
    request = urllib.request.Request(url, headers={"User-Agent": "babel-digital-dict"})
    with urllib.request.urlopen(request, timeout=data_sources.downloads.DOWNLOAD_TIMEOUT_SECONDS) as response:
      with temporary_path.open("wb") as output:
        size = data_sources.downloads.copy_response(response, output)

    count = sum(1 for _ in records(temporary_path))
    if not count:
      raise ValueError("empty JSONL download")

  print(f"Downloaded {size:,} bytes, {count:,} records: {destination}", flush=True)
  return True


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--output", type=pathlib.Path)
  parser.add_argument("--edition", choices=("simple", "full"), default="simple")
  args = parser.parse_args()
  try:
    source = PATH_FULL_SOURCE if args.edition == "full" else tools.paths.PATH_WIKTIONARY_SOURCE
    destination = (args.output or source.parent) / source.name
    if args.edition == "full":
      download(destination, URL_ENGLISH)
    else:
      download(destination)
  except (OSError, ValueError) as error:
    print(f"Error: {error}", file=sys.stderr)
    return 1
  return 0


if __name__ == "__main__":
  sys.exit(main())
