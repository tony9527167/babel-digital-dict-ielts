"""Download validated Simple English Wiktionary JSONL snapshots."""

import argparse
import collections.abc
import json
import pathlib
import sys
import tempfile
import typing
import urllib.request

URL_SIMPLE_ENGLISH = "https://kaikki.org/dictionary/downloads/simple/simple-extract.jsonl"
PATH_ASSETS = pathlib.Path(__file__).resolve().parent / "assets"
DOWNLOAD_TIMEOUT_SECONDS = 60
CHUNK_BYTES = 1024 * 1024


def records(path: pathlib.Path) -> collections.abc.Iterator[dict[str, typing.Any]]:
  """Stream JSON objects and reject malformed or non-object records."""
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
        if not isinstance(record.get("word"), str) or not record["word"].strip():
          raise ValueError("expected a non-empty word")
        yield record
      except ValueError as error:
        raise ValueError(f"{path}:{number}: {error}") from error


def download(destination: pathlib.Path) -> bool:
  if destination.exists():
    print(f"Skipped existing snapshot: {destination}", flush=True)
    return False

  destination.parent.mkdir(parents=True, exist_ok=True)
  temporary_path = None
  try:
    request = urllib.request.Request(URL_SIMPLE_ENGLISH, headers={"User-Agent": "babel-digital-dict"})
    with urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response:
      with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".tmp", delete=False) as temporary:
        temporary_path = pathlib.Path(temporary.name)
        size = 0
        while chunk := response.read(CHUNK_BYTES):
          temporary.write(chunk)
          size += len(chunk)

      expected = response.headers.get("Content-Length")
      if expected is not None and size != int(expected):
        raise ValueError("incomplete download")

    count = sum(1 for _ in records(temporary_path))
    if not count:
      raise ValueError("empty JSONL download")

    temporary_path.replace(destination)
    print(f"Downloaded {size:,} bytes, {count:,} records: {destination}", flush=True)
    return True
  finally:
    if temporary_path is not None:
      temporary_path.unlink(missing_ok=True)


def main() -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--output", type=pathlib.Path, default=PATH_ASSETS)
  args = parser.parse_args()
  try:
    download(args.output / "simple-extract.jsonl")
  except (OSError, ValueError) as error:
    print(f"Error: {error}", file=sys.stderr)
    return 1
  return 0


if __name__ == "__main__":
  sys.exit(main())
