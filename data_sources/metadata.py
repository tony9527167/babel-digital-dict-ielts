"""Shared dictionary source definitions and presentation order."""

import typing

SOURCE_ID_DEFAULT = "default"
SOURCE_ID_OXFORD = "oxford"
SOURCE_ID_MY_NEW_WORD = "my-new-word"
SOURCE_ID_WIKTIONARY = "wiktionary"
SOURCE_ID_WIKTIONARY_SIMPLE = "wiktionary-simple"
SOURCE_ID_CHATGPT = "chatgpt"

SOURCES_ORDER = [
    SOURCE_ID_DEFAULT,
    SOURCE_ID_OXFORD,
    SOURCE_ID_MY_NEW_WORD,
    SOURCE_ID_WIKTIONARY_SIMPLE,
    SOURCE_ID_WIKTIONARY,
    SOURCE_ID_CHATGPT,
]

SOURCES = {
    SOURCE_ID_DEFAULT: {
        "id": SOURCE_ID_DEFAULT,
        "name": "analysis of Cambridge English IELTS material",
        "url": "https://github.com/tony9527167/babel-digital-dict",
    },
    SOURCE_ID_OXFORD: {
        "id": SOURCE_ID_OXFORD,
        "name": "Oxford Learner's Dictionary",
        "url": "https://www.oxfordlearnersdictionaries.com/wordlists/",
        "license": "Proprietary",
    },
    SOURCE_ID_MY_NEW_WORD: {
        "id": SOURCE_ID_MY_NEW_WORD,
        "name": "My new word vocabulary",
        "url": "https://github.com/tony9527167/babel-digital-dict-ielts",
        "license": "Public Domain",
    },
    SOURCE_ID_WIKTIONARY_SIMPLE: {
        "id": SOURCE_ID_WIKTIONARY_SIMPLE,
        "name": "Simple English Wiktionary",
        "url": "https://simple.wiktionary.org/",
        "license": "CC-BY-SA and GFDL",
    },
    SOURCE_ID_WIKTIONARY: {
        "id": SOURCE_ID_WIKTIONARY,
        "name": "English Wiktionary",
        "url": "https://en.wiktionary.org/",
        "license": "CC-BY-SA and GFDL",
    },
    SOURCE_ID_CHATGPT: {
        "id": SOURCE_ID_CHATGPT,
        "name": "ChatGPT 6.1 Sol generated content",
        "license": "Public Domain",
    },
}


def source_order(source: typing.Mapping[str, typing.Any]) -> int:
  identifier = source["id"]
  group = "chatgpt" if identifier.startswith("chatgpt-") else identifier
  return SOURCES_ORDER.index(group) if group in SOURCES_ORDER else len(SOURCES_ORDER)


def prepare_sources(document: typing.MutableMapping[str, typing.Any]) -> None:
  """Fill absent known metadata and sort without replacing existing values or IDs."""
  sources = document.get("sources", [])
  for source in sources:
    for key, value in SOURCES.get(source["id"], {}).items():
      source.setdefault(key, value)

  sources.sort(key=source_order)
