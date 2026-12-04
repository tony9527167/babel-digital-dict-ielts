# Simple English Wiktionary

<!-- cspell:ignore Kaikki wiktextract -->

Download the Kaikki JSONL snapshot, export selected vocabulary to DDDF, then merge:

```sh
python data_sources/wiktionary/fetch.py

python data_sources/wiktionary/parser.py --headwords-from data_sources/oxford/assets/
# or
python data_sources/wiktionary/parser.py --headwords-from entries/

python tools/merge_data_sources.py "data_sources/wiktionary/assets/words.*.yaml" --dry-run
python tools/merge_data_sources.py "data_sources/wiktionary/assets/words.*.yaml"
python tools/check_wiktionary_coverage.py
```

- Files default to `data_sources/wiktionary/assets/`. Existing downloads are skipped.
- `--headwords-from` accepts a YAML file, directory or quoted glob; repeat it to
  combine inputs. Matching is case-sensitive; spelling references stay references.
  Empty directories are skipped; the combined inputs must contain DDDF files.
- The parser imports definitions, available examples, labels and UK IPA. Parsing
  and merging work offline.
- Parser `--source FILE` selects the JSONL; exports default to its directory.
  Both downloader and parser accept `--output DIRECTORY`.
- Exports replace `words.*.yaml` in the output directory. Keep previous exports
  to preserve sense IDs; keep handwritten edits in `entries/`.
- Review duplicate meanings and missing examples before merging. Add
  `--with-phrases` to merge phrases. Coverage checks raw headword presence,
  ignoring case; it does not check exported senses.

Source: [Simple English Wiktionary via Kaikki](https://kaikki.org/simplewiktionary/).
Licence: CC-BY-SA and GFDL; attribution is included in exports.

To use the full English Wiktionary instead of Simple English:

```sh
wget https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz
7za x raw-wiktextract-data.jsonl.gz
python data_sources/wiktionary/parser.py --source path/to/raw-wiktextract-data.jsonl --headwords-from entries/
```

Replace `path/to/` with the extraction directory. Correct the exported Simple
English source metadata before merging.

Query the raw snapshot with the same output format as `tools/querier.py`:

```sh
python tools/query_wiktionary.py dictionary
python tools/query_wiktionary.py dict
```

Matching ignores case. Exact matches show all definitions and examples; prefixes
show up to three definitions per headword. Use `--source FILE` for another JSONL.
