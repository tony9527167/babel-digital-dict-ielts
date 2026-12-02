# Oxford vocabulary sources

Download the Oxford 3000/5000, OPAL spoken/written phrases and single words, and Oxford Phrase List PDFs:

```sh
python data_sources/oxford/fetch.py
```

Downloads use `YYYY-MM-DD.<original filename>.pdf`, replacing spaces with hyphens and using today’s date in Shanghai. Existing files with the same name are overwritten after the PDF download succeeds. Use `--date 2026-12-02` to choose the filename date or `--output <directory>` to choose another directory.

Parse all downloaded PDFs after installing `requirements.txt`:

```sh
pip install -r requirements.txt

python data_sources/oxford/parser.py
```

The default input is the script's directory, regardless of the working directory. Pass one or more PDF files or directories to limit the inputs:

```sh
python data_sources/oxford/parser.py data_sources/oxford/2026-12-02.The_Oxford_3000_by_CEFR_level.pdf
python data_sources/oxford/parser.py data_sources/oxford
```

Each PDF produces JSON and DDDF Source v1 YAML beside it, using the same filename stem and replacing existing output files.

| Source                           | JSON fields                                                          | DDDF mapping                                   |
| -------------------------------- | -------------------------------------------------------------------- | ---------------------------------------------- |
| Oxford 3000/5000                 | Headword, CEFR level, parts of speech, homograph number, gloss, page | Headword, parts of speech, CEFR, gloss senses  |
| OPAL spoken/written single words | Headword, parts of speech, frequency sublist, page                   | Headword and parts of speech; no inferred CEFR |
| OPAL spoken/written phrases      | Phrase headword, functional area, page                               | Headword only                                  |
| Oxford Phrase List               | Phrase headword, CEFR level, indented illustrations, page            | Headword only                                  |

JSON records share `headword`, `level`, `pos`, `homograph`, `gloss`, and `page`; unavailable values are `null` or an empty `pos` list. OPAL word records add `sublist`; OPAL phrase records add `functional_area`. Oxford Phrase List records may add `illustrations`, which preserve the source's indented examples and phrase variants without guessing which are complete sentences. Wrapped phrases and illustrations are joined. Standard part-of-speech abbreviations are normalised, including missing punctuation in the source.

DDDF merges repeated headwords and parts of speech and retains the earliest stated CEFR level. Distinct glosses become sense definitions with unique IDs; glosses are short meaning hints, not complete dictionary definitions. Missing definitions and examples are omitted. Homographs, page numbers, OPAL sublists, and functional areas remain in JSON. Phrase details, including phrase CEFR levels and illustrations, also remain in JSON until a DDDF phrase mapping is agreed. No parts of speech are invented for phrases. Source JSON preserves headword spellings and notation. DDDF phrase headwords expand clear alternatives and optional wording, preserving shared context and grammatical combinations. Linguistic punctuation, including apostrophes, hyphens, and question marks, is retained. Templates with ellipses or placeholders (`sb`, `sth`), and unresolved notation, stay in JSON and are omitted from DDDF. Expanded headwords are deduplicated.

Every YAML document declares `sources` with ID `oxford`, and each exported entry has `source_ids: [oxford]`. Gloss senses also declare `source_ids: [oxford]`. The source URL is the [Oxford word-list page](https://www.oxfordlearnersdictionaries.com/wordlists/). `license: Proprietary` records the copyright status; it does not grant redistribution rights. Oxford reserves its rights in its [legal notice](https://www.oxfordlearnersdictionaries.com/legal-notice.html). Attribution is `(c) Oxford University Press`.

The parser is split into the CLI and DDDF export (`parser.py`), Oxford 3000/5000 extraction (`cefr.py`), OPAL extraction (`academic.py`), Oxford Phrase List extraction (`phrases.py`), and shared PDF layout helpers (`pdf_layout.py`).

Run regression tests:

```sh
python data_sources/oxford/test_parser.py
python -m unittest discover -s tests
```
