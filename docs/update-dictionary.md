# Update sources and entries

Run commands from the repository root; use `python3` if needed.

## 1. Refresh sources

```sh
python data_sources/oxford/fetch.py
python data_sources/oxford/parser.py
```

Install [dependencies](build-dictionary.md#1-install-dependencies) first.
Parsing overwrites generated JSON/YAML, so keep curated edits in `entries/`.
Existing downloads are skipped; remove a snapshot to download it again.
See the [Oxford guide](../data_sources/oxford/README.md) for selected inputs and
current HTML filename limitations. Use the
[Wiktionary guide](../data_sources/wiktionary/README.md) to refresh its exports.
For other sources, add attributed DDDF YAML under `data_sources/`.

## 2. Preview and merge

```sh
python tools/merge_data_sources.py --dry-run
python tools/merge_data_sources.py
git diff -- entries/
```

Source YAML is read recursively, including older dated versions. ChatGPT samples
are excluded from directory imports; review and match them to dictionary senses
before explicitly passing individual sample files.
Pass specific source files or directories as positional arguments to limit imports.
Only single-word headwords are merged by default; hyphenated words are included.
Add `--with-phrases` to merge headwords containing whitespace as well:

```sh
python tools/merge_data_sources.py --with-phrases --dry-run
python tools/merge_data_sources.py --with-phrases
```

Each letter file reports elapsed processing time in seconds (loading, merging and
rendering when changed). Written files also report their write time. A final
summary on standard output lists the combined processing and writing time for
every processed file, including unchanged files and dry runs.

The merger adds missing content, keeps existing scalar values and references,
unions `vocabulary_lists`, and selects the earliest CEFR level. Repeated runs leave
unchanged files alone.
Source definitions and `SOURCES_ORDER` live in `data_sources/metadata.py`.
Change that list to adjust the top-level source order on subsequent merges.
The default order is `default`, `oxford`, `my-new-word`, `wiktionary-simple`,
`chatgpt`; `chatgpt-*` IDs belong to the `chatgpt` group. Other sources follow
in their existing order.
Existing metadata and source IDs are preserved; absent known metadata is filled
from the shared definitions.

Apply upstream corrections and deletions manually in `entries/`.

## 3. Complete entries

Definitions, examples and translations may come from third-party
dictionaries, AI services or manual editing. Different fields within a sense may
come from different sources. Review their meaning, part of speech and consistency;
an example and its translation must match the sense they illustrate.

Declare each source in the document's `sources` with its licence and attribution,
and record the contributing sources in the sense's `source_ids`. For AI content,
identify the service and model. Keep existing attribution when supplementing a
sense from another source; `source_ids` lists contributors to the sense rather
than tracking each field separately.

Edit `entries/words.*.yaml` using the [DDDF rules](digital-dict-data-format.md),
or prepare attributed DDDF YAML under `data_sources/` and merge it with
`tools/merge_data_sources.py`. Add missing definitions, translations,
pronunciations and inflections; give each completed sense at least one natural
example and keep sense IDs stable.
Imported skeletons may lack senses, and phrases may also lack parts of speech.
Leave unavailable fields absent.

## 4. Validate and rebuild

Run the [validation checks](validation.md), then
[build and query](build-dictionary.md#6-build-and-query-the-compact-file).
Review the final diff.
