# Oxford vocabulary sources

## Supported lists

| Source                                                                                               | Input                                 | `vocabulary_lists`           |
| ---------------------------------------------------------------------------------------------------- | ------------------------------------- | ---------------------------- |
| [Oxford 3000 / 5000](https://www.oxfordlearnersdictionaries.com/wordlists/oxford3000-5000)           | CEFR PDFs                             | `oxford-3000`, `oxford-5000` |
| [OPAL](https://www.oxfordlearnersdictionaries.com/wordlists/opal)                                    | Spoken/written words and phrases PDFs | `oxford-opal`                |
| [Oxford Phrase List](https://www.oxfordlearnersdictionaries.com/wordlists/oxford-phrase-list)        | PDF                                   | `oxford-phrase-list`         |
| [Academic Word List](https://www.oxfordlearnersdictionaries.com/wordlist/american_english/academic/) | HTML, all 10 sublists                 | `oxford-awl`                 |

## Download, parse and merge

Run from the repository root:

```sh
python -m pip install -r requirements.txt
python data_sources/oxford/fetch.py
python data_sources/oxford/parser.py
python tools/merge_data_sources.py data_sources/oxford --dry-run
python tools/merge_data_sources.py data_sources/oxford
```

The downloader fetches all supported lists. Filenames use the Shanghai date;
`--date YYYY-MM-DD` and `--output <directory>` override the defaults. Validated
downloads replace files with the same name.

The parser writes JSON and DDDF YAML beside each PDF or AWL HTML page, replacing
previous output. Pass files or directories to limit parsing. Keep curated edits
in `entries/`; pass selected YAML files to the merger to exclude older snapshots.

## Export rules

- DDDF records source attribution and actual list membership; merging unions memberships.
- Available word CEFR levels and parts of speech are retained. Glosses are meaning
  hints, not complete definitions. Missing content is omitted.
- Phrase alternatives are expanded; unresolved templates stay in JSON. Phrase
  levels, illustrations, sublists and other source details also stay in JSON.
- AWL preserves American-list spellings and derived words without inferring CEFR,
  parts of speech, word families or spelling references. Bound forms such as
  `-dimensional` stay in JSON. Review UK/US equivalents before merging.

See the [DDDF specification](../../docs/digital-dict-data-format.md) for field rules.
Oxford content uses `source_ids: [oxford]` and `license: Proprietary`; attribution
is not redistribution permission. See [Oxford's legal notice](https://www.oxfordlearnersdictionaries.com/legal-notice.html).

## Tests

```sh
python data_sources/oxford/test_parser.py
python -m unittest discover -s tests
```
