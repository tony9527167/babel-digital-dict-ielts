# Project rules

## Coding style

- Use UTF-8, LF, and Python 3 with type hint.
- Keep functions under 100 lines and files under 500 lines.
- Declare and initialize variables near first use; keep related operations together.
- Separate logical steps with blank lines, not individual statements.
- Give functions one responsibility. Extract cohesive logic, not trivial helpers just to shorten code.
- Group related state in small structs and update consistent fields together.
- Prefer guard clauses over deep nesting, and switches or named helpers over nested ternaries.
- Use descriptive names, include units in duration names, and remove unused includes.

## DDDF YAML style

- Keep YAML keys directly adjacent to their values or child items; do not insert blank lines immediately after `translations:`, `sources:`, or `entries:` at any nesting level.
- Use one blank line between completed blocks (for example, between `translations` and `sources`) and between entities (sources, entries, word forms, parts of speech, senses, and examples).
- Use UK spellings for full entries. Equivalent US spellings contain only `headword` and `ref`; keep distinct UK meanings separate and preserve searchable inflections.
- Give each sense in the IELTS dictionary at least one natural example matching its meaning and part of speech. Keep all `ipa` values double-quoted.
- Record the Oxford (CEFR) level under the part of speech it describes, as `cefr` directly below `part_of_speech`; use the earliest level when homographs repeat a part of speech.
