# Update sources and entries

Run commands from the repository root; use `python3` if needed.

## 1. Refresh sources

```sh
python data_sources/oxford/fetch.py
python data_sources/oxford/parser.py
```

Install [dependencies](build-dictionary.md#1-install-dependencies) first.
Parsing overwrites generated JSON/YAML, so keep curated edits in `entries/`.
See the [Oxford guide](../data_sources/oxford/README.md) for selected inputs and options.
For other sources, add attributed DDDF YAML under `data_sources/`.

## 2. Preview and merge

```sh
python tools/merge_data_sources.py --dry-run
python tools/merge_data_sources.py
git diff -- entries/
```

By default, all source YAML is read recursively, including older dated versions.
Pass specific source files or directories as positional arguments to limit imports.

The merger adds missing content, keeps existing scalar values and references,
unions `vocabulary_lists`, and selects the earliest CEFR level. Repeated runs leave
unchanged files alone.
Apply upstream corrections and deletions manually in `entries/`.

## 3. Complete entries

Edit `entries/words.[a-z].yaml` using the [DDDF rules](digital-dict-data-format.md).
Add missing definitions, translations, pronunciations, inflections and examples;
keep sense IDs stable. Imported skeletons may lack senses, and phrases may also
lack parts of speech. Leave unavailable fields absent.

## 4. Validate and rebuild

Run the [validation checks](validation.md), then
[build and query](build-dictionary.md#6-build-and-query-the-compact-file).
Review the final diff.
