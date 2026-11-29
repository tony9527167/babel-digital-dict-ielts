#!/usr/bin/env python3
"""Count dictionary entries in entries/words.*.yaml (requires PyYAML)."""
import pathlib
import yaml


PATH_BASE = pathlib.Path(__file__).resolve().parent / "entries"


def main() -> None:
    files = sorted(PATH_BASE.glob("words.[a-z].yaml"))
    if not files:
        raise SystemExit(f"No words.[a-z].yaml files found in {PATH_BASE}.")

    full_entries = 0
    references = 0
    for path in files:
        with path.open(encoding="utf-8") as source:
            document = yaml.safe_load(source)
        for entry in document["entries"]:
            if "ref" in entry:
                references += 1
            else:
                full_entries += 1

    total = full_entries + references
    print(
        f"Contains {full_entries:,} full entries and {references:,} spelling "
        f"references ({total:,} headwords total) across {len(files):,} YAML files."
    )


if __name__ == "__main__":
    main()
