"""Shared records for Oxford HTML vocabulary sources."""

import typing


class EntryDetails(typing.TypedDict, total=False):
  uk_ipa_url: str
  us_ipa_url: str
  opal_lists: dict[str, str]
  vocabulary_lists: list[str]
  topics: list[str]
  subtopics: list[str]
  word_class: str
  sublist: int
  functional_area: str
  illustrations: list[str]


class Entry(EntryDetails):
  headword: str
  level: str | None
  pos: list[str]
  homograph: int | None
  gloss: str | None
  page: int
