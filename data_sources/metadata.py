# cSpell:ignore ecdict
"""Shared dictionary source definitions and presentation order."""

import typing

SOURCES_ORDER = ["default", "oxford", "chatgpt", "doubao", "ecdict"]
SOURCES = {
    "default": {
        "id": "default",
        "name": "analysis of Cambridge English IELTS material",
        "url": "https://github.com/tony9527167/babel-digital-dict",
        "attribution": "babel-digital-dict contributors",
    },
    "oxford": {
        "id": "oxford",
        "name": "Oxford Learner's Dictionary",
        "url": "https://www.oxfordlearnersdictionaries.com/wordlists/",
        "license": "Proprietary",
        "attribution": "(c) Oxford University Press",
    },
    "chatgpt-6_1-sol": {
        "id": "chatgpt-6_1-sol",
        "name": "ChatGPT 6.1 Sol generated content",
        "license": "Public Domain",
    },
    "doubao": {
        "id": "doubao",
        "name": "Doubao generated content",
        "license": "Public Domain",
    },
    "ecdict": {
        "id": "ecdict",
        "name": "ECDICT English definitions",
        "license": "MIT",
        "url": "https://github.com/skywind3000/ECDICT",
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
