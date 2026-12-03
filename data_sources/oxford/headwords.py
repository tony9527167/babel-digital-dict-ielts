"""Expand Oxford's phrase notation into searchable DDDF headwords."""

import re

TRADEMARK_SYMBOLS = str.maketrans("", "", "™®℠")

# These source patterns share several words; splitting slash-adjacent tokens loses that context.
PHRASE_ALTERNATIVES = {
    "I was going to / we are going to": ("I was going to", "we are going to"),
    "I want to talk about / look at / say": ("I want to talk about", "I want to look at", "I want to say"),
    "recognize/be aware of/bear in mind": ("recognize", "be aware of", "bear in mind"),
    "to/should/need to": ("to", "should", "need to"),
    "was/have been": ("was", "have been"),
    "the/an effect(s) on": ("the effect on", "the effects on", "an effect on"),
}
OPTIONAL_WORDING = re.compile(r"\(([^()]*)\)")
TOKEN_ALTERNATIVES = re.compile(r"[A-Za-z]+(?:/[A-Za-z]+)+")
TEMPLATE_NOTATION = re.compile(r"…|\.{3}|\b(?:sb|sth)\b")
EDITORIAL_MARKERS = re.compile(r"[()/]")


def remove_trademarks(headword: str) -> str:
  return headword.translate(TRADEMARK_SYMBOLS).strip()


def expand_phrase_headwords(headword: str) -> list[str]:
  """Preserve linguistic punctuation; omit templates and unresolved editorial notation."""
  headword = remove_trademarks(headword)
  if TEMPLATE_NOTATION.search(headword):
    return []

  variants = [headword]

  for pattern, alternatives in PHRASE_ALTERNATIVES.items():
    replacements: list[str] = []

    for variant in variants:
      if pattern in variant:
        replacements.extend(variant.replace(pattern, alternative) for alternative in alternatives)
      else:
        replacements.append(variant)

    variants = replacements

  pending = list(variants)
  expanded = []

  while pending:
    variant = pending.pop(0)
    optional = OPTIONAL_WORDING.search(variant)
    if optional:
      prefix, suffix = variant[:optional.start()], variant[optional.end():]
      pending.extend([prefix + suffix, prefix + optional[1] + suffix])
      continue

    token_choices = TOKEN_ALTERNATIVES.search(variant)
    if token_choices:
      prefix, suffix = variant[:token_choices.start()], variant[token_choices.end():]
      pending.extend(prefix + choice + suffix for choice in token_choices[0].split("/"))
      continue

    variant = " ".join(variant.split())
    if variant and not EDITORIAL_MARKERS.search(variant) and variant not in expanded:
      expanded.append(variant)

  return expanded
