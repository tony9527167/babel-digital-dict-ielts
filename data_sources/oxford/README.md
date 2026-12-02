# Oxford vocabulary sources

## Supported lists

| Source                                                                                               | Input                                 | `vocabulary_lists`           |
| ---------------------------------------------------------------------------------------------------- | ------------------------------------- | ---------------------------- |
| [Oxford 3000 / 5000](https://www.oxfordlearnersdictionaries.com/wordlists/oxford3000-5000)           | CEFR PDFs                             | `oxford-3000`, `oxford-5000` |
| [OPAL](https://www.oxfordlearnersdictionaries.com/wordlists/opal)                                    | Spoken/written words and phrases PDFs | `oxford-opal`                |
| [Oxford Phrase List](https://www.oxfordlearnersdictionaries.com/wordlists/oxford-phrase-list)        | PDF                                   | `oxford-phrase-list`         |
| [Academic Word List](https://www.oxfordlearnersdictionaries.com/wordlist/american_english/academic/) | HTML, all 10 sublists                 | `oxford-awl`                 |
| [Topics](https://www.oxfordlearnersdictionaries.com/topic/) | HTML, all categories and topic word lists | No list membership; exports `topics` |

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
`--date YYYY-MM-DD` and `--output <directory>` override the defaults. Existing
snapshots are skipped; new downloads are validated before saving.

The parser writes JSON and DDDF YAML beside each PDF, AWL or topic word-list HTML page, replacing
previous output. Pass files or directories to limit parsing. Keep curated edits
in `entries/`; pass selected YAML files to the merger to exclude older snapshots.

The merger preserves headword spelling when choosing entry files: leading
apostrophes and hyphens are ignored, accented initials use their base letter,
and other initials (including numbers) go in `words.other.yaml`.

## Export rules

- `BLACKLISTED_HEADWORDS` in `parser.py` excludes exact headwords from JSON and
  DDDF YAML exports. The blacklist currently contains `18`.
- Bound forms starting with `-`, such as suffixes, are excluded from both exports.
- DDDF records source attribution and actual list membership; merging unions memberships.
- Available word CEFR levels and parts of speech are retained. Glosses are meaning
  hints, not complete definitions. Missing content is omitted.
- Phrase alternatives are expanded; unresolved templates stay in JSON. Phrase
  levels, illustrations, sublists and other source details also stay in JSON.
- AWL preserves American-list spellings and derived words without inferring CEFR,
  parts of speech, word families or spelling references. Review UK/US equivalents
  before merging.
- Topics follow the index and category links, fetching each complete topic once
  without repeating subtopic filters. `topics` contains the parent category and
  page heading, for example `[Animals, Birds]`, without duplicates. Parent categories
  are checked against the 18 Oxford categories in `vocabulary.py`. Available
  parts of speech and CEFR levels (including C2) are retained. Subtopic identifiers
  and original word-class labels stay in JSON. Labels such as idiom and
  abbreviation do not create grammatical parts of speech. The index and category
  pages are read for discovery without saving snapshots. Topic pages use
  `YYYY.MM.DD.topic.<category>.<topic>.html`, for example
  `2026.12.02.topic.animals.birds.html`. Category slugs use the official category
  name; topic slugs come from the URL. The parser preserves the page heading's
  spelling and punctuation and validates the category against the filename.
  Existing `Oxford-Topic-*.html` snapshots remain supported. Existing topic files
  are skipped before downloading.

See the [DDDF specification](../../docs/digital-dict-data-format.md) for field rules.
Oxford content uses `source_ids: [oxford]` and `license: Proprietary`; attribution
is not redistribution permission. See [Oxford's legal notice](https://www.oxfordlearnersdictionaries.com/legal-notice.html).

## Tests

```sh
python data_sources/oxford/test_parser.py
python -m unittest discover -s tests
```
