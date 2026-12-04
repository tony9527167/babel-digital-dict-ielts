#!/usr/bin/env python3
"""Convert each assets/*.txt vocabulary list to an adjacent DDDF YAML file."""

import pathlib
import sys
import typing

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

import tools.merge_data_sources

PATH_ASSETS = pathlib.Path(__file__).resolve().parent / "assets"

SOURCE_ID = "my-new-word"
SOURCE = {
    "id": SOURCE_ID,
    "name": "My new word vocabulary",
    "url": "https://github.com/tony9527167/babel-digital-dict-ielts",
    "license": "Public Domain",
}


def parse(path: pathlib.Path) -> dict[str, typing.Any]:
  """Preserve headwords and phrases, omitting blank lines and exact duplicates."""
  headwords = dict.fromkeys(line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip())
  return {
      "format": "DDDF",
      "version": 1,
      "language": "en",
      "sources": [SOURCE],
      "entries": [{
          "headword": headword,
          "source_ids": [SOURCE_ID]
      } for headword in headwords],
  }


def main() -> int:
  paths = sorted(PATH_ASSETS.glob("*.txt"))
  for path in paths:
    document = parse(path)
    output = path.with_suffix(".yaml")
    output.write_text(tools.merge_data_sources.render(document), encoding="utf-8", newline="\n")
    print(f"{path.name} -> {output.name}: {len(document['entries'])} entries")

  if not paths:
    print(f"No .txt files found in {PATH_ASSETS}")

  return 0


if __name__ == "__main__":
  sys.exit(main())
