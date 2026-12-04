# Digital Dictionary Data Format (DDDF)

DDDF is a way to describe digital dictionary data in two forms:

- **Source format:** human-readable, editable UTF-8 YAML. It is the source of
  truth for maintaining English definitions and other dictionary content.
- **Runtime format:** DDDC Compact v1, generated from source with a search index
  and independently encoded MessagePack entries. Its layout is specified below;
  version 1 uses no compression. Offsets allow readers to retrieve individual
  entries without loading the entire dictionary, although the current Python
  query tool loads the file into RAM.

The workflow is: edit YAML source, validate and convert it, then deploy the
generated runtime data to the device. Runtime files are regenerated from source
rather than edited by hand. Both forms represent the same logical dictionary
content, though the runtime representation may reorganize it for lookup.

An _entry_ includes
attributes such as a headword, pronunciations, word forms, and senses grouped by
part of speech. Additional attributes may be introduced as the format evolves.
Examples and usage notes belong to individual senses so their meanings stay clear.

This document specifies version 1 of the source and compact structures.

## Source format v1

### Examples

These two minimal examples show a word with a definition and an imported phrase
headword. An entry requires only `headword`; `parts_of_speech` is optional.

The `apple` example includes a part of speech and one sense:

```yaml
format: DDDF
version: 1

entries:
  - headword: apple
    parts_of_speech:
      - part_of_speech: noun
        senses:
          - id: apple.1
            definition: a round fruit with green, red, or yellow skin
```

A phrase headword imported from Oxford can omit `parts_of_speech`:

```yaml
format: DDDF
version: 1

entries:
  - headword: in the context of
```

The following complete YAML document uses `dream` to demonstrate noun and verb
senses, alternative inflections and related words. It includes three core
word senses rather than every meaning of the word.
Definitions, translations and sentences below are written for this example.

<!-- cspell:ignore driːm -->

```yaml
format: DDDF
version: 1
language: en
translations:
  - zh-CN

sources:
  - id: default # Used when a sense omits source_ids.
    name: Project-authored example content
    license: MIT
    url: "https://github.com/tony9527167/babel-digital-dict"

  - id: chatgpt-6_1-sol
    name: ChatGPT 6.1 Sol generated content
    license: Public Domain

entries:
  - headword: dream
    topics:
      - sleep
      - hopes
    ipa: "driːm"
    word_forms:
      - form: dreams
        kind: plural
        part_of_speech: noun
      - form: dreams
        kind: third_person_singular
        part_of_speech: verb
      - form: dreamed
        kind: past_tense
        part_of_speech: verb
      - form: dreamt
        kind: past_tense
        part_of_speech: verb
      - form: dreamed
        kind: past_participle
        part_of_speech: verb
      - form: dreamt
        kind: past_participle
        part_of_speech: verb
      - form: dreaming
        kind: present_participle
        part_of_speech: verb
    parts_of_speech:
      - part_of_speech: noun
        senses:
          - id: dream.1
            definition: An experience of images, events or feelings in your mind while you sleep.
            translations:
              zh-CN: 梦；睡梦
            codes:
              - C
            examples:
              - text: In my dream, I was walking through a forest of blue trees.
                translations:
                  zh-CN: 梦里，我走在一片蓝色树林中。
          - id: dream.2
            definition: Something you strongly hope to achieve or experience.
            translations:
              zh-CN: 梦想；愿望
            codes:
              - C
            usage_notes: Often followed by "of" and a noun or an -ing form, or by a to-infinitive.
            examples:
              - text: Her dream is to open a small bookshop by the sea.
                translations:
                  zh-CN: 她的梦想是在海边开一家小书店。
            relations:
              - type: synonym
                headword: ambition
      - part_of_speech: verb
        senses:
          - id: dream.3
            definition: To experience images, events or feelings in your mind while sleeping.
            source_ids:
              - chatgpt-6_1-sol
            translations:
              zh-CN: 做梦；梦见
            codes:
              - I
              - T
            usage_notes: Both dreamed and dreamt are accepted past-tense and past-participle forms.
            examples:
              - text: I dreamed about the mountains last night.
                translations:
                  zh-CN: 我昨晚梦见了群山。
              - text: She dreamt that her house could fly.
                translations:
                  zh-CN: 她梦见自己的房子会飞。
```

### Structure and field rules

Every source document requires `format`, `version` and a non-empty `entries` list.
Each entry requires `headword`; spelling references require both `headword` and
`ref`. Other entry fields are optional. Imported words and phrases may contain
only a headword, with optional source attribution, until definitions are added.
Do not create an empty `parts_of_speech` list or invent a part of speech for a
phrase that has none in the source.
Omit fields with no content instead of writing empty values or `null`.

| Field                            | Meaning                                                                                                                                  |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `format`, `version`              | Format name and schema version.                                                                                                          |
| `language`                       | Definition language; defaults to `en`.                                                                                                   |
| `translations`                   | At document level, available languages; inside a sense or example, translated text keyed by language, such as `zh-CN`.                   |
| `sources`, `source_ids`          | Source declarations and provenance ID lists on entries or senses. A sense uses `default` when declared unless overridden.                |
| `headword`, `ipa`, `topics`      | Unique word or phrase, pronunciation and topic tags. Use UK spelling for full entries.                                                   |
| `vocabulary_lists`               | Optional, unique vocabulary-list identifiers for this entry, such as `oxford-3000` and `oxford-opal`.                                    |
| `ref`                            | Target headword for a spelling-only reference entry; omit all fields except `headword` and `ref`.                                        |
| `word_forms`                     | Inflections, identified by `form`, `kind` and `part_of_speech`; alternatives such as `dreamed` and `dreamt` use separate items.          |
| `parts_of_speech`, `senses`      | Optional meanings grouped by full part-of-speech names, such as `noun` and `verb`. Imported groups may omit senses until completed.      |
| `cefr`                           | Level directly below `part_of_speech`; retain the earliest source level for that part of speech.                                         |
| Sense `id`, `definition`         | Unique meaning ID and English definition. Number across all parts of speech: `dream.1`–`dream.3`. Keep IDs stable when reordering.       |
| `codes`, `labels`, `usage_notes` | Grammar codes, register/domain labels and usage guidance for that sense.                                                                 |
| `examples`                       | Sentences under `text`, with optional translations.                                                                                      |
| `relations`                      | Related words: `type` (`synonym`, `antonym`, `see_also`) and `headword`; optional `sense_id` identifies a specific meaning.              |

Use [Cambridge grammar codes](https://dictionary.cambridge.org/help/codes.html)
without brackets: `C` = countable, `U` = uncountable or singular, `I` = intransitive,
`T` = transitive. Listing `I` and `T` allows either use. Keep usage labels such as
`informal` or `legal` in `labels`.

Optional entry fields `uk_ipa_url` and `us_ipa_url` contain absolute URLs to
UK and US pronunciation MP3 files respectively.

The `ipa` field always contains the UK International Phonetic Alphabet (IPA)
representation in DDDF v1 and compact DDDC v1.

Use UTF-8, LF and two-space YAML indentation. Double-quote all `ipa` values.
Lists preserve display order.
Headwords, source IDs and sense IDs must be unique within their respective scopes;
any `sense_id` reference must resolve to a sense of the related headword.

Use `source_ids` consistently as a non-empty list of source IDs, even for a
single source, for example `source_ids: [oxford]`. Do not use a singular `source`
field. Each ID must resolve to a declaration in the document's `sources`.
An entry's `source_ids` attributes its headword and other entry-level data,
including imported vocabulary skeletons that do not yet have senses.
A sense's `source_ids` attributes that sense's content and overrides the declared
`default` source. Entry-level attribution does not change the attribution of
existing senses. When combining source lists for the same entity, retain unique
IDs from both lists.
A source's `license` records its stated licence or proprietary status; an
attribution declaration does not itself grant permission to reuse the content.

### Vocabulary-list membership

Use entry-level `vocabulary_lists` for list membership, independently of source
attribution (`source_ids`), subject matter (`topics`) and part-of-speech CEFR levels.
Omit it when membership is unknown. Use a non-empty list of unique, stable,
lowercase identifiers separated by hyphens; no document-level registry is required.

```yaml
entries:
  - headword: example
    source_ids: [oxford]
    vocabulary_lists: [oxford-3000, oxford-5000]
```

This illustrates the structure, not verified membership. Current Oxford exports
use `oxford-3000`, `oxford-5000`, `oxford-opal`, `oxford-phrase-list` and
`oxford-awl`.
Other lists can use identifiers such as `cet4`, `cet6`, `gre` and `ielts`.

Mark only actual source-list membership; do not infer membership from CEFR levels
or another list. Merge memberships by union, retaining first-seen order. List
membership does not attribute definitions: keep sense provenance in `source_ids`.
OPAL subdivisions, AWL sublists and word families stay in source JSON for now.
Spelling references still contain only `headword` and `ref`; their displayed
content comes from the target, without implying identical list membership.
Compact entries preserve `vocabulary_lists` with the other source fields.

### Headword text and source notation

A `headword` is a searchable word or phrase, not a letters-only identifier.
Preserve spaces, Unicode letters, and linguistic punctuation, including apostrophes
(`don't`), hyphens (`well-being`), and sentence punctuation (`How are you?`).
Do not restrict headwords to `a-zA-Z` or remove punctuation indiscriminately.

Expand editorial notation from imported word lists into separate headwords when
its meaning is clear:

- Complete alternatives: `I was going to / we are going to` becomes
  `I was going to` and `we are going to`.
- Shared wording: `I want to talk about / look at / say` becomes
  `I want to talk about`, `I want to look at`, and `I want to say`.
- Local alternatives: `in/within the context of` becomes `in the context of`
  and `within the context of`.
- Optional wording: `I (just) want to` becomes `I want to` and `I just want to`.
  Optional suffixes such as `effect(s)` produce `effect` and `effects`.

Parentheses and slashes used as editorial markers must not remain in exported
headwords. Expand complete wording rather than splitting every slash or deleting
parentheses mechanically. Preserve grammatical combinations; for example,
`the/an effect(s) on` gives `the effect on`, `the effects on`, and `an effect on`,
not `an effects on`. Deduplicate identical expanded headwords and merge their
available content using the normal entry rules. Keep different phrases as separate
entries rather than using spelling references.

An ellipsis (`…` or `...`) usually marks a slot in an unfinished phrase template,
as in `How about…?`. Placeholders such as `sb` and `sth` also mark templates.
Until a template mapping is defined, keep these records and any ambiguous or
unresolved notation in the original source JSON; omit them from DDDF export.
Do not invent missing wording or delete a slot to manufacture a complete phrase.
The source JSON retains the original notation even when DDDF exports expanded
headwords. These are import rules for editorial notation, not a blanket ban on
all punctuation in every language.

### Spelling references

Keep definitions under the UK headword. An equivalent US spelling uses a reference:

```yaml
- headword: colour
  parts_of_speech:
    - part_of_speech: noun
      senses:
        - id: colour.1
          definition: The visual quality that distinguishes red, blue, green, and other hues.
          examples:
            - text: Choose a colour that matches your curtains.

- headword: color
  ref: colour
```

A reference contains only `headword` and `ref`. Its target must be a full entry in
the same dictionary, including across source files. Self-references, reference
chains, and cycles are invalid. Merge distinct senses and topic tags into the
target before replacing an entry with a reference. Preserve US inflections in
the target's `word_forms` so they remain searchable.

Only merge equivalent spellings. Keep separate entries when UK usage differs
by meaning or part of speech, such as `story`/`storey`, `tire`/`tyre`,
`program`/`programme`, and `license`/`licence`.

Each sense in this IELTS dictionary should have at least one natural, modern
example sentence illustrating that sense and part of speech. Reference entries
inherit examples and all other content from their targets.

### Runtime lookup and display

Index lowercase headwords and word forms: `dreams`, `dreamed` and `dreamt` all
find `dream`. Combine matches for the same entry and sort prefix results by
normalized spelling, then headword.

Index reference headwords as aliases of their targets. Resolve a reference before
retrieving content, show the UK headword, and deduplicate results by target headword.

Show the headword and, when available, a first-sense preview in results; show all senses in order
in details, with scrolling or paging for long entries. The Python query tool
prints up to three senses per entry for prefix matches, and all senses with
available IPA, Chinese translations and examples for exact matches. It reads
`build/output.dddc`; the compact layout is specified below.

### Parts of speech

`tools/dddf_pos.py` defines the canonical DDDF abbreviations and full names.
Code references named constants such as `POS_NOUN = "n."` when mapping source labels.
Store the full name in `part_of_speech`; abbreviations are labels for display and conversion.
Each source maps its own labels to these canonical abbreviations before resolving the full name.
For example, Oxford `adj.` maps to `adj.` (`adjective`).
Unrecognised source labels must not be written as DDDF parts of speech.

| Abbreviation   | Full name            |
| -------------- | -------------------- |
| `n.`           | `noun`               |
| `v.`           | `verb`               |
| `adj.`         | `adjective`          |
| `adv.`         | `adverb`             |
| `prep.`        | `preposition`        |
| `conj.`        | `conjunction`        |
| `pron.`        | `pronoun`            |
| `det.`         | `determiner`         |
| `num.`         | `number`             |
| `exclam.`      | `exclamation`        |
| `art.`         | `article`            |
| `modal v.`     | `modal verb`         |
| `auxiliary v.` | `auxiliary verb`     |
| `indef. art.`  | `indefinite article` |
| `def. art.`    | `definite article`   |
| `phrasal v.`   | `phrasal verb`       |
| `linking v.`   | `linking verb`       |
| `inf. marker`  | `infinitive marker`  |

## Compact format v1

Compact files use the `.dddc` extension.
All integers are unsigned and stored in little-endian order.
All text uses UTF-8. Offsets are byte offsets from the file start.

Compact file contains sections in order:

1. header
2. metadata
3. search directory
4. search keys
5. entry directory
6. entry data

### Headers

The header occupies 40 bytes.

| field                   | type    | note              |
| ----------------------- | ------- | ----------------- |
| magic                   | 4 bytes | ASCII `DDDC`      |
| version                 | uint32  | 1                 |
| compression             | uint32  | 0, no compression |
| entry_count             | uint32  |                   |
| search_count            | uint32  |                   |
| metadata_offset         | uint32  |                   |
| search_directory_offset | uint32  |                   |
| search_keys_offset      | uint32  |                   |
| entry_directory_offset  | uint32  |                   |
| entry_data_offset       | uint32  |                   |

### Metadata

One MessagePack map occupies the bytes between `metadata_offset` and `search_directory_offset`.
It preserves the source language, translation languages and source attribution.

The metadata map contains a `docs` list, in source filename order.
Each item preserves that document's language, translation languages,
and source declarations.

The optional `built_at` field is an integer Unix timestamp in seconds recording
when the compact file was generated. Older files may omit it. A fixed timestamp
may be supplied for reproducible builds. This field does not change the v1 header.

### Search directory and keys

Each search record occupies 12 bytes:

| field      | type   | note                              |
| ---------- | ------ | --------------------------------- |
| key_offset | uint32 | absolute offset of the search key |
| key_length | uint32 | search key length in bytes        |
| entry_id   | uint32 | zero-based full-entry ID          |

Keys are lowercase headwords, reference headwords and word forms.
Keys have no terminating NUL byte.

Records are sorted by UTF-8 key bytes, then target headword bytes.
Duplicate pairs of key and entry_id are removed.
Multiple entries may share a search key.

### Entry directory and data

Entry IDs are assigned by sorting full headwords by UTF-8 bytes.

Each entry directory record occupies 8 bytes:

| Field       | Type   | Meaning                              |
| ----------- | ------ | ------------------------------------ |
| data_offset | uint32 | Absolute offset of the encoded entry |
| data_length | uint32 | Encoded entry length in bytes        |

Each full entry is encoded independently as a MessagePack map,
preserving its source fields and list order.

Reference entries have no entry data. Their search keys point
directly to the target full entry.
