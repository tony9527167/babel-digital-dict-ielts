"""Apply DDDF layout to YAML containers before serialization."""

import collections.abc
import io
import re
import typing

import ruamel.yaml.comments
import ruamel.yaml.emitter
import ruamel.yaml.tokens

ENTITY_KEYS = {
    "entries": ("headword", ),
    "sources": ("id", ),
    "parts_of_speech": ("part_of_speech", ),
    "word_forms": ("form", "kind", "part_of_speech"),
    "senses": ("id", ),
    "examples": ("text", ),
}
DOCUMENT_CONTENT_KEYS = ("sources", "entries")


class DictionaryEmitter(ruamel.yaml.emitter.RoundTripEmitter):
  """Remove wrapping spaces from plain scalars without changing block or quoted text."""

  def write_plain(self, text: typing.Any, split: typing.Any = True) -> None:
    destination = self.stream
    buffer = io.StringIO()
    try:
      self.stream = buffer
      super().write_plain(text, split)
    finally:
      self.stream = destination

    destination.write(re.sub(r"[ \t]+(?=\r?\n)", "", buffer.getvalue()))


def clean_comment_spacing(value: typing.Any) -> typing.Any:
  """Discard inherited blank lines without discarding actual YAML comments."""
  if isinstance(value, ruamel.yaml.tokens.CommentToken):
    lines = [line for line in value.value.splitlines() if line.strip()]
    if not lines:
      return None

    prefix = "\n" if value.value.startswith("\n") else ""
    value.value = prefix + "\n".join(lines) + "\n"
    return value

  if isinstance(value, list):
    return [token for token in (clean_comment_spacing(item) for item in value) if token is not None]

  return value


def clear_inherited_spacing(value: typing.Any) -> None:
  comments = value.ca
  if comments.comment is not None:
    cleaned = [clean_comment_spacing(slot) for slot in comments.comment]
    comments.comment = cleaned if any(cleaned) else None
  for key, tokens in list(comments.items.items()):
    cleaned = [clean_comment_spacing(slot) for slot in tokens]
    if any(cleaned):
      comments.items[key] = cleaned
    else:
      del comments.items[key]
  comments.end[:] = [token for token in (clean_comment_spacing(token) for token in comments.end) if token is not None]


def prepare_layout(value: typing.Any, field: str = "", root: bool = True) -> typing.Any:
  """Space completed collections and entity siblings using their DDDF structure."""
  if isinstance(value, collections.abc.MutableMapping):
    if not isinstance(value, ruamel.yaml.comments.CommentedMap):
      value = ruamel.yaml.comments.CommentedMap(value)
    clear_inherited_spacing(value)
    previous = None
    for index, key in enumerate(value):
      value[key] = prepare_layout(value[key], field=key, root=False)
      completed_block = isinstance(previous, (collections.abc.Mapping, list)) and bool(previous)
      if index and (completed_block or (root and key in DOCUMENT_CONTENT_KEYS)):
        value.yaml_set_comment_before_after_key(key, before="\n")
      previous = value[key]

  elif isinstance(value, list):
    if not isinstance(value, ruamel.yaml.comments.CommentedSeq):
      value = ruamel.yaml.comments.CommentedSeq(value)
    clear_inherited_spacing(value)
    for index, child in enumerate(value):
      value[index] = prepare_layout(child, root=False)
      if field in ENTITY_KEYS:
        value.fa.set_block_style()
        if isinstance(value[index], ruamel.yaml.comments.CommentedMap):
          value[index].fa.set_block_style()
        if index:
          value.yaml_set_comment_before_after_key(index, before="\n")

  return value
