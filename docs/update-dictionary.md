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
The default order is `default`, `oxford`, `chatgpt`, `ecdict`; `chatgpt-*` IDs
belong to the `chatgpt` group. Other sources follow in their existing order.
Existing metadata and source IDs are preserved; absent known metadata is filled
from the shared definitions.

Apply upstream corrections and deletions manually in `entries/`.

## 3. Complete entries

Definitions, examples and translations may come from ECDICT, other third-party
dictionaries, AI services or manual editing. Different fields within a sense may
come from different sources. Review their meaning, part of speech and consistency;
an example and its translation must match the sense they illustrate.

Declare each source in the document's `sources` with its licence and attribution,
and record the contributing sources in the sense's `source_ids`. For AI content,
identify the service and model. Keep existing attribution when supplementing a
sense from another source; `source_ids` lists contributors to the sense rather
than tracking each field separately.

Edit `entries/words.[a-z].yaml` using the [DDDF rules](digital-dict-data-format.md),
or prepare attributed DDDF YAML under `data_sources/` and merge it with
`tools/merge_data_sources.py`. Add missing definitions, translations,
pronunciations, inflections and optional examples; keep sense IDs stable.
Imported skeletons may lack senses, and phrases may also lack parts of speech.
Leave unavailable fields absent.

### Import from ECDICT

For ECDICT, query the local CSV for existing headwords and preview the merge:

```sh
python tools/merge_ecdict.py path/to/ECDICT --dry-run
python tools/merge_ecdict.py path/to/ECDICT
```

The positional argument accepts a repository directory or a CSV file. Use
`--entries` to select another entry directory. Only existing headwords are queried;
spelling references remain unchanged. Recognised part-of-speech prefixes become
DDDF groups, and missing definitions receive stable IDs and ECDICT attribution.
Existing senses, CEFR levels and other curated fields are preserved. Duplicate
definitions are compared without case, whitespace or trailing full stops.
Repeated runs leave unchanged files alone. The summary reports additions and
headwords without usable definitions.

The merger also fills missing `translations.zh-CN` on ECDICT-attributed senses,
including senses imported by earlier runs. Existing Chinese translations and
other languages are preserved. Chinese glosses are matched by part of speech;
the same broad gloss is used for each sense in that group because ECDICT does
not align its Chinese glosses to individual English senses. Unlabelled glosses
are skipped. Files receiving translations declare `zh-CN` at document level.

ECDICT generally provides no examples; examples are optional for this import.
Pronunciations are not imported because this script cannot verify UK IPA.

## 4. Validate and rebuild

Run the [validation checks](validation.md), then
[build and query](build-dictionary.md#6-build-and-query-the-compact-file).
Review the final diff.
