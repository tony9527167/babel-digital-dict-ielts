# cSpell:ignore senseid
"""Extract written Chinese equivalents and associate translation tables with definitions."""

import re
import typing

import data_sources.wiktionary.vocabulary

MIN_HEADING_WORDS = 3
CHINESE_CODES = {"zh", "cmn", "zh-Hans", "zh-Hant"}
WRITTEN_CHINESE_LANGUAGES = {
    "chinese", "mandarin", "chinese mandarin", "mandarin chinese", "written chinese", "standard chinese",
    "standard mandarin", "simplified chinese", "traditional chinese"
}
WRITTEN_CHINESE_LABELS = WRITTEN_CHINESE_LANGUAGES | {
    "simplified", "traditional", "formal", "literary", "written", "standard"
}


def equivalents(translation: dict[str, typing.Any]) -> list[str]:
  code = translation.get("lang_code", translation.get("code"))
  if code not in CHINESE_CODES:
    return []

  language = translation.get("lang", "Chinese").casefold().replace("-", " ")
  if language not in WRITTEN_CHINESE_LANGUAGES:
    return []

  labels = translation.get("tags", []) + translation.get("raw_tags", [])
  if any(label.casefold().replace("-", " ") not in WRITTEN_CHINESE_LABELS for label in labels):
    return []

  values = []
  for field in ("word", "alt"):
    text = translation.get(field)
    if not isinstance(text, str):
      continue
    for form in re.split(r"\s*[/／]\s*", text):
      value = form.strip()
      if re.search(r"[\u3400-\u9fff]", value) and value not in values:
        values.append(value)
  return values


def normalized_gloss(text: str) -> str:
  return " ".join(re.findall(r"\w+", text.casefold()))


def matching_sense(translation: dict[str, typing.Any], senses: list[dict[str, typing.Any]]) -> int | None:
  identifier = translation.get("senseid")
  if identifier:
    matches = [index for index, sense in enumerate(senses) if identifier in sense.get("senseid", [])]
    if len(matches) == 1:
      return matches[0]

  gloss = normalized_gloss(translation.get("sense") or translation.get("english") or "")
  if not gloss:
    return 0 if len(senses) == 1 else None

  candidates = []
  for index, sense in enumerate(senses):
    glosses = sense.get("glosses", []) + [data_sources.wiktionary.vocabulary.definition(sense)]
    if any(normalized_gloss(text) == gloss for text in glosses):
      candidates.append(index)
  if candidates:
    return candidates[0] if len(candidates) == 1 else None

  # Translation headings often abbreviate the beginning of a leaf definition.
  tokens = [token for token in gloss.split() if token not in {"a", "an", "the"}]
  if len(tokens) < MIN_HEADING_WORDS:
    return None

  pattern = "^" + r"(?: \w+){0,2} ".join(re.escape(token) for token in tokens) + r"(?: |$)"
  candidates = []
  for index, sense in enumerate(senses):
    glosses = sense.get("glosses", [])
    if not glosses:
      continue
    leaf = " ".join(token for token in normalized_gloss(glosses[-1]).split() if token not in {"a", "an", "the"})
    if re.search(pattern, leaf):
      candidates.append(index)
  return candidates[0] if len(candidates) == 1 else None


def collect(record: dict[str, typing.Any]) -> list[list[str]]:
  senses = record.get("senses", [])
  result: list[list[str]] = [[] for _ in senses]
  for index, sense in enumerate(senses):
    for translation in sense.get("translations", []):
      result[index].extend(equivalents(translation))

  for translation in record.get("translations", []):
    matched_index = matching_sense(translation, senses)
    if matched_index is not None:
      result[matched_index].extend(equivalents(translation))
  return [list(dict.fromkeys(values)) for values in result]


def unmatched(record: dict[str, typing.Any]) -> list[dict[str, typing.Any]]:
  """Keep useful unmatched equivalents for review rather than discarding them."""
  result = []
  for translation in record.get("translations", []):
    values = equivalents(translation)
    if values and matching_sense(translation, record.get("senses", [])) is None:
      result.append({
          "headword": record["word"],
          "pos": record.get("pos"),
          "translation": translation,
          "equivalents": values
      })
  return result
