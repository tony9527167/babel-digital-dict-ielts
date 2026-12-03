# Project rules

## Coding style

- Use UTF-8, LF, and Python 3 with type hint.
- Import Python modules with `import package` or `import package.module`, and access their members through the module namespace. Do not use `from ... import ...` or aliases that hide the module namespace. Use absolute imports for repository modules.
- Keep functions under 100 lines and files under 500 lines.
- Declare and initialize variables near first use; keep related operations together.
- Use one blank line between logical steps inside functions: setup and iteration, completed loops and subsequent processing, independent validation guards, and result preparation and return or output. Separate test setup, execution, and assertions in the same way.
- Keep closely related statements together, including a value and its immediate validation, consecutive assignments, and updates to the same state. Do not insert a blank line after every statement or immediately after a block header.
- Separate long `if` / `elif` / `else` branches with one blank line when they implement distinct processing paths; keep short, tightly related alternatives compact. Use `tools/merge_data_sources.py` as a reference for this spacing style.
- Give functions one responsibility. Extract cohesive logic, not trivial helpers just to shorten code.
- Group related state in small structs and update consistent fields together.
- Prefer guard clauses over deep nesting, and switches or named helpers over nested ternaries.
- Use descriptive names, include units in duration names, and remove unused includes.
- Never add test code for scripts intended for one-time use. Validate their results directly instead.

## DDDF YAML style

- Keep top-level blocks in this order: `format`, `version`, `language`, optional `translations`; then `sources`; then `entries`. Separate the three blocks with one blank line. Generate and rewrite DDDF YAML through `tools/merge_data_sources.py`'s shared `render()` function.
- Keep YAML keys directly adjacent to their values or child items; do not insert blank lines immediately after `translations:`, `sources:`, or `entries:` at any nesting level.
- Use one blank line between completed blocks (for example, between `translations` and `sources`) and between entities (sources, entries, word forms, parts of speech, senses, and examples).
- Use UK spellings for full entries. Equivalent US spellings contain only `headword` and `ref`; keep distinct UK meanings separate and preserve searchable inflections.
- Give each sense in the IELTS dictionary at least one natural example matching its meaning and part of speech. Keep all `ipa` values double-quoted.
- Record the Oxford (CEFR) level under the part of speech it describes, as `cefr` directly below `part_of_speech`; use the earliest level when homographs repeat a part of speech.
