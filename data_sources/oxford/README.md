# Oxford vocabulary parser

Run from the repository root after installing `requirements.txt`:

```sh
python data_sources/oxford/parser.py data_sources/oxford/2026-12-02.The_Oxford_3000_by_CEFR_level.pdf
```

Each run writes JSON and DDDF Source v1 YAML beside the input PDF, using the same filename stem. JSON retains the original records and fields unchanged.

YAML maps `headword` directly, expands `pos` into `parts_of_speech`, and places `level` in each part's `cefr`. Repeated headwords and parts of speech are merged; the earliest CEFR level is retained. Distinct non-empty glosses become sense definitions with unique IDs. Glosses are short meaning hints rather than complete dictionary definitions. Missing definitions and examples are omitted. Homograph numbers and page numbers are omitted from YAML. Source headword spellings are preserved.

Run regression tests:

```sh
python data_sources/oxford/test_parser.py
python -m unittest discover -s tests
```
