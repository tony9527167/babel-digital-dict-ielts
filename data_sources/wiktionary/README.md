# Wiktionary

<!-- cspell:ignore Kaikki wiktextract -->

Install dependencies: `python -m pip install -r requirements.txt`.

Full English Wiktionary:

```sh
python data_sources/wiktionary/fetch.py --edition full
python data_sources/wiktionary/parser.py --source data_sources/wiktionary/assets/full/raw-wiktextract-data.jsonl.gz --headwords-from entries/ --output data_sources/wiktionary/assets/full
python tools/merge_data_sources.py "data_sources/wiktionary/assets/full/words.*.yaml" --dry-run
python tools/merge_data_sources.py "data_sources/wiktionary/assets/full/words.*.yaml"
```

Simple English Wiktionary:

```sh
python data_sources/wiktionary/fetch.py
python data_sources/wiktionary/parser.py --headwords-from entries/
python tools/merge_data_sources.py "data_sources/wiktionary/assets/words.*.yaml" --dry-run
python tools/merge_data_sources.py "data_sources/wiktionary/assets/words.*.yaml"
```

- Imports definitions, up to two examples per sense, labels, UK IPA and available
  standard written Chinese translations, preserving Traditional and Simplified forms.
  Dialect, colloquial and unrecognised language or qualifier labels are excluded.
  Translations that cannot be matched to a sense go into `unmatched-translations.jsonl` for review.
- Reads JSONL or gzip directly. The full download includes all languages;
  the parser selects English records matching the requested headwords.
- `--headwords-from` accepts a DDDF file, directory or quoted glob, including
  `data_sources/oxford/assets/`; repeat it to combine inputs. Matching is case-sensitive.
- Downloads skip existing files. `--output DIRECTORY` changes the destination.
  Parser output defaults to `data_sources/wiktionary/assets/` regardless of the snapshot location and replaces `words.*.yaml`
  and the review file. Keep separate directories for each edition.
- Attribution follows the snapshot filename (`simple-*` means Simple English);
  parser `--edition simple|full` overrides it. Review exports before merging.

Query or check coverage; both accept `--source FILE`:

```sh
python tools/query_wiktionary.py dictionary
python tools/query_wiktionary.py dict
python tools/check_wiktionary_coverage.py
```

Sources: [English via Kaikki](https://kaikki.org/dictionary/rawdata.html) and
[Simple English via Kaikki](https://kaikki.org/simplewiktionary/).
Licence: CC-BY-SA and GFDL; attribution is included in exports.
