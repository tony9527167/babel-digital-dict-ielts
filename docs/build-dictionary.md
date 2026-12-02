# Build an IELTS dictionary

Run commands from the repository root; use `python3` if needed.

## 1. Install dependencies

```sh
python -m pip install -r requirements.txt
npm install
```

## 2. Prepare vocabulary

Prepare an initial word list by either analysing Cambridge English IELTS books
4–21 or combining the Oxford 3000 and Oxford 5000. Deduplicate the headwords
and save them as DDDF YAML under `data_sources/`.

To download and parse Oxford lists, including available CEFR levels:

```sh
python data_sources/oxford/fetch.py
python data_sources/oxford/parser.py
```

The parser writes JSON and DDDF YAML beside downloaded PDFs and AWL HTML,
marking actual list
membership with `vocabulary_lists`. See the
[Oxford guide](../data_sources/oxford/README.md) for import details.

## 3. Merge entries

```sh
python tools/merge_data_sources.py "data_sources/oxford/*.yaml" --dry-run
python tools/merge_data_sources.py "data_sources/oxford/*.yaml"
```

This merges Oxford DDDF YAML into existing `entries/words.[a-z].yaml` files,
creating missing files. The pattern includes all Oxford lists; pass the two
3000/5000 YAML paths instead to use only those lists. Omit source arguments to
read all YAML under `data_sources/` recursively.
Use `--entries build/entries` to build separately from the maintained dictionary.

## 4. Complete content

Use ECDICT and ChatGPT to add pronunciations, inflections, definitions,
translations and a natural example for every sense. This step is editorial.
Follow the [DDDF rules](digital-dict-data-format.md) for UK spellings, US references,
CEFR levels and source attribution. Omit unavailable fields.

## 5. Validate

Run the [validation checks](validation.md) and review content completeness.

## 6. Build and query the compact file

```sh
python tools/dddf_convert.py --src entries --output build/ielts.dddc
python tools/querier.py abandon
python tools/querier.py aba
```

The converter creates `build/`. Queries support exact and prefix matches,
including spelling references and inflections. Change `--src` for a separate build.

For later changes, see [Update sources and entries](update-dictionary.md).
