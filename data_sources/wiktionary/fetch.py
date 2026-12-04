"""Download validated Simple English Wiktionary JSONL snapshots."""

import argparse
import collections.abc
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
PATH_ASSETS = tools.paths.PATH_WIKTIONARY_ASSETS


def records(path: pathlib.Path, *, english_only: bool = False) -> collections.abc.Iterator[dict[str, typing.Any]]:
  """Stream word records, skipping whitespace entries and hard redirects."""
  with path.open(encoding="utf-8") as source:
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


def download(destination: pathlib.Path) -> bool:
  if destination.exists():
    print(f"Skipped existing snapshot: {destination}", flush=True)
    return False

  destination.parent.mkdir(parents=True, exist_ok=True)
  with data_sources.downloads.snapshot(destination) as temporary_path:
    request = urllib.request.Request(URL_SIMPLE_ENGLISH, headers={"User-Agent": "babel-digital-dict"})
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
  parser.add_argument("--output", type=pathlib.Path, default=PATH_ASSETS)
  args = parser.parse_args()
  try:
    download(args.output / tools.paths.PATH_WIKTIONARY_SOURCE.name)
  except (OSError, ValueError) as error:
    print(f"Error: {error}", file=sys.stderr)
    return 1
  return 0


if __name__ == "__main__":
  sys.exit(main())
