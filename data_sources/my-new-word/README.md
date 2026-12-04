# My new word vocabulary sources

Personal vocabulary lists published in the public domain.

Run from the repository root:

```sh
python3 data_sources/my-new-word/parser.py
```

Converts each `assets/*.txt` file (one word or phrase per line) to an adjacent
`assets/*.yaml` file in DDDF format. Blank lines and exact duplicates are skipped;
spelling, capitalisation and phrases are preserved. Entries contain headwords and
source attribution only.
