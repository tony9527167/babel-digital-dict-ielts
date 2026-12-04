"""Read alphabetised dictionary YAML files for reporting tools."""

import collections.abc
import pathlib
import typing

import yaml


def word_files(directory: pathlib.Path) -> list[pathlib.Path]:
  paths = sorted(directory.glob("words.*.yaml"))
  if not paths:
    raise ValueError(f"No words.*.yaml files found in {directory}")

  return paths


def entries(paths: list[pathlib.Path],
            *,
            allow_missing: bool = False) -> collections.abc.Iterator[tuple[pathlib.Path, dict[str, typing.Any]]]:
  for path in paths:
    with path.open(encoding="utf-8") as source:
      document = yaml.safe_load(source)

    items = (document.get("entries") or []) if allow_missing else document["entries"]
    for entry in items:
      yield path, entry
