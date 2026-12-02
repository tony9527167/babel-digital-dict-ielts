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
python tools/count_entries.py
python tools/check_oxford_coverage.py
npm run spell:check
git diff --check
```

- Entry counts include unfinished skeletons.
- Coverage compares headwords, including references, against Oxford JSON.
  It ignores case and normalises source notation; it does not check meanings or
  inflections. Missing vocabulary is reported without failing the command.
- Use `--verbose` for unmatched headwords, or `--entries` and `--oxford` for
  other input directories. For JSON output, create `build/` first, then run
  `python tools/check_oxford_coverage.py --json > build/oxford-coverage.json`.
- CSpell excludes entry YAML and generated Oxford JSON/YAML. Husky checks
  spelling and staged whitespace errors before commits.

## Build and CI

[Build and query the compact file](build-dictionary.md#6-build-and-query-the-compact-file).
GitHub Actions runs spelling checks, tests and conversion. Download `ielts-dddc`
from a successful workflow run.
