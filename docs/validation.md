# Validate dictionary changes

Run from the repository root after [installing dependencies](build-dictionary.md#1-install-dependencies).

## Content

Follow the [DDDF specification](digital-dict-data-format.md). Review unique
headwords and sense IDs, reference targets, attribution and examples for each
completed sense. Tests and conversion do not verify meaning or completeness.

## Checks

```sh
python data_sources/oxford/test_parser.py
python -m unittest discover -s tests
python tools/analyse.py
python tools/check_oxford_coverage.py
python tools/check_wiktionary_coverage.py
npm run spell:check
git diff --check
```

- Entry counts include unfinished skeletons.
- `analyse.py` counts unique headwords including references but excluding phrases,
  and entries excluding references (including phrases). Oxford CEFR counts full
  headwords with recorded CEFR levels, including Oxford Topics words, once at
  their earliest recognised level. Oxford 3000/5000 headwords with missing or
  unrecognised levels count as `Other`. Content coverage requires at
  least one definition under a named part of speech; the fuller count also
  requires entry IPA and an example in the same sense as the definition.
  Oxford Topics counts unique non-phrase headwords per top-level category;
  a headword can belong to multiple categories. Content coverage excludes phrases.
- Oxford coverage compares headwords, including references, against JSON in
  `data_sources/oxford/assets/`.
  It ignores case and normalises source notation; it does not check meanings or
  inflections. Missing vocabulary is reported without failing the command.
- Use `--verbose` for unmatched headwords, or `--entries` and `--oxford` for
  other input directories. For JSON output, create `build/` first, then run
  `python tools/check_oxford_coverage.py --json > build/oxford-coverage.json`.
- Wiktionary coverage checks headword presence in its JSONL snapshot, ignoring
  case and surrounding whitespace. It exits with 1 for missing words and 2 for
  input errors; it does not verify sense content or parser export coverage.
- Husky checks spelling and staged whitespace errors before commits.
  CSpell excludes entry YAML, but its Oxford exclusions still target the old
  directory and do not cover the new Wiktionary assets.

Current checks are not all green: Oxford tests still use old downloader arguments
and snapshot paths, and the query-path test expects `output.dddc` instead of
`output.dddc`. Generated assets also cause spelling failures. These need code,
test and configuration fixes; a successful conversion alone does not validate them.

## Build and CI

[Build and query the compact file](build-dictionary.md#6-build-and-query-the-compact-file).
GitHub Actions runs spelling checks, tests and conversion. Download `ielts-dddc`
from a successful workflow run.
