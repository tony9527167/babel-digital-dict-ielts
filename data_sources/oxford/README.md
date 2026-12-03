# Oxford vocabulary sources

## Supported lists

| Source                                                                                               | Input                                     | `vocabulary_lists`                   |
| ---------------------------------------------------------------------------------------------------- | ----------------------------------------- | ------------------------------------ |
| [Oxford 3000 / 5000](https://www.oxfordlearnersdictionaries.com/wordlists/oxford3000-5000)           | Combined word-list HTML                                 | `oxford-3000`, `oxford-5000`         |
| [OPAL](https://www.oxfordlearnersdictionaries.com/wordlists/opal)                                    | Combined word-list HTML     | `oxford-opal`                        |
| [Oxford Phrase List](https://www.oxfordlearnersdictionaries.com/wordlists/oxford-phrase-list)        | Word-list HTML                            | `oxford-phrase-list`                 |
| [Academic Word List](https://www.oxfordlearnersdictionaries.com/wordlist/american_english/academic/) | HTML, all 10 sublists                     | `oxford-awl`                         |
| [Topics](https://www.oxfordlearnersdictionaries.com/topic/)                                          | HTML, all categories and topic word lists | No list membership; exports `topics` |

## Download, parse and merge

Run from the repository root:

```sh
python -m pip install -r requirements.txt
python data_sources/oxford/fetch.py
python data_sources/oxford/parser.py
python tools/merge_data_sources.py data_sources/oxford/assets --dry-run
python tools/merge_data_sources.py data_sources/oxford/assets
```

Downloads default to `data_sources/oxford/assets/`; `--output DIRECTORY` overrides
the directory. Filenames have no date prefix; there is no `--date` option.
Existing snapshots are skipped; remove a file to download it again.
Topic index and category pages are cached in `assets/navigation/`, separately
from parsable topic word lists. Delete that directory to refresh topic discovery.

Oxford 3000/5000 uses `oxford3000-5000.html`; each row retains its actual list
memberships, part of speech and CEFR level. Old CEFR PDFs are excluded from
directory parsing. OPAL uses `opal.html` and the Phrase List uses
`oxford-phrase-list.html`; their old PDFs are also excluded from directory parsing.
Only HTML inputs are supported.

OPAL JSON retains spoken/written word sublists and phrase-group identifiers in
`opal_lists`, using the HTML attribute values. Available parts of speech are
retained; no CEFR levels are inferred. Phrase List JSON retains the HTML CEFR
levels. HTML list pages do not include the PDF usage illustrations.

The parser writes JSON and DDDF YAML beside each vocabulary or topic HTML page, replacing
previous output. Pass files or directories to limit parsing. Keep curated edits
in `entries/`; pass selected YAML files to the merger to exclude older snapshots.

Oxford Phrase List, OPAL and AWL parsing are opt-in, including for explicit file
paths. Enable them independently with `--phrase-list`, `--opal` and `--awl`, or
combine all three to parse every supported list:

```sh
python data_sources/oxford/parser.py --phrase-list --opal --awl
```

New topic filenames also fail the topic recogniser; topic import needs a code fix.

The merger preserves headword spelling when choosing entry files: leading
apostrophes and hyphens are ignored, accented initials use their base letter,
and other initials (including numbers) go in `words.other.yaml`.

## Export rules

- Word-list MP3 links are exported as absolute `uk_ipa_url` and `us_ipa_url`
  fields in JSON and DDDF YAML when present. These fields contain audio URLs;
  `ipa` remains the phonetic transcription. For repeated headwords, YAML retains
  the first available URL for each accent.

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
  `topic.<category>.<topic>.html`, for example
  `topic.animals.birds.html`. Category slugs use the official category
  name; topic slugs come from the URL. The parser preserves the page heading's
  spelling and punctuation for recognised inputs. Category validation currently
  requires the older `YYYY.MM.DD.topic.<category>.<topic>.html` names.
  Existing `Oxford-Topic-*.html` snapshots can be passed explicitly.
  Existing topic files are skipped before downloading.

See the [DDDF specification](../../docs/digital-dict-data-format.md) for field rules.
Oxford content uses `source_ids: [oxford]` and `license: Proprietary`; attribution
is not redistribution permission. See [Oxford's legal notice](https://www.oxfordlearnersdictionaries.com/legal-notice.html).

## Tests

```sh
python -m unittest discover -s tests
```
