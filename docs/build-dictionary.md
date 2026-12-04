# Build an IELTS dictionary

Run commands from the repository root; use `python3` if needed.

## 1. Install dependencies

```sh
python -m pip install -r requirements.txt
npm install
```

To fetch and parse all supported sources, merge entries, and build
`build/output.dddc` in one command:

```sh
python tools/build.py
```

Existing downloads are reused. The full build merges words and phrases
and excludes unreviewed ChatGPT samples. The build stops if any step fails.
The builder scans source directories alphabetically and runs each available
`fetch.py` followed by `parser.py`. Optional arguments are supplied by the
source's `build.json`, keyed by script filename. Sources containing only data
are included by the merge step.
The individual steps are described below.

## 2. Prepare vocabulary

Prepare an initial word list by either analysing Cambridge English IELTS books
4–21 or combining the Oxford 3000 and Oxford 5000. Deduplicate the headwords
and save them as DDDF YAML under `data_sources/`.

To download and parse Oxford lists, including available CEFR levels:

```sh
python data_sources/oxford/fetch.py
python data_sources/oxford/parser.py
```

The parser removes trademark symbols from headwords and writes JSON and DDDF
YAML beside downloaded vocabulary and topic HTML, marking actual list
membership with `vocabulary_lists`. See the
[Oxford guide](../data_sources/oxford/README.md) for import details and supported
HTML filenames. Downloads and generated files live in
`data_sources/oxford/assets/`.

To supplement existing vocabulary with definitions and examples, follow the
[Wiktionary guide](../data_sources/wiktionary/README.md).

## 3. Merge vocabulary sources

```sh
python tools/merge_data_sources.py --dry-run
python tools/merge_data_sources.py
```

The merger adds source content to `entries/` while preserving existing values.
Review the diff before building.

## 4. Complete content

Add attributed definitions, translations and examples to the appropriate
`data_sources/` provider files. This step is editorial.
Follow the [DDDF rules](digital-dict-data-format.md) for UK spellings, US references,
CEFR levels and source attribution. Omit unavailable fields.

ChatGPT samples under `data_sources/chatgpt/` retain their original definitions,
examples, translations and attribution for matching against another dictionary.
Directory imports skip these samples. Match senses by meaning and part of speech
before importing reviewed individual files explicitly; sense order and IDs from
different dictionaries do not establish a match.

## 5. Validate

Run the [validation checks](validation.md) and review content completeness.

## 6. Build and query the compact file

```sh
python tools/dddf_convert.py
python tools/querier.py --info
python tools/querier.py abandon
python tools/querier.py aba
```

The converter reads `entries/` and creates `build/output.dddc`, which the query
tool reads. Queries support exact and prefix matches, including spelling references
and inflections. Use `--src DIRECTORY` and `--output FILE` for a separate build;
the query tool currently has no input-path option. CI explicitly builds
`build/output.dddc` for its downloadable artifact.

Each build records `built_at` as Unix seconds in its metadata. `--info` shows
the dictionary path, entry count and build time in UTC; older files show an
unknown build time. Add `--built-at SECONDS` to the converter for reproducible
builds with a fixed timestamp, for example `--built-at 0`.

For later changes, see [Update sources and entries](update-dictionary.md).
