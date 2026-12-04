# cSpell:ignore intj
"""Wiktionary labels and gloss conversion shared by import and query tools."""

import typing

import tools.dddf_pos

POS_ABBREVIATIONS = {
    "noun": tools.dddf_pos.POS_NOUN,
    "verb": tools.dddf_pos.POS_VERB,
    "adj": tools.dddf_pos.POS_ADJECTIVE,
    "adv": tools.dddf_pos.POS_ADVERB,
    "name": tools.dddf_pos.POS_NOUN,
    #
    "pron": tools.dddf_pos.POS_PRONOUN,
    "det": tools.dddf_pos.POS_DETERMINER,
    "prep": tools.dddf_pos.POS_PREPOSITION,
    "conj": tools.dddf_pos.POS_CONJUNCTION,
    "intj": tools.dddf_pos.POS_EXCLAMATION,
    #
    "num": tools.dddf_pos.POS_NUMBER,
    "article": tools.dddf_pos.POS_ARTICLE,
}


def definition(sense: dict[str, typing.Any]) -> str:
  return " ".join(text.strip() for text in sense.get("glosses", []) if isinstance(text, str) and text.strip())
