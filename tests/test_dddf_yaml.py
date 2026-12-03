# cSpell:ignore scalarstring
"""Regression coverage for structural DDDF layout and preserved YAML content."""

import copy
import pathlib
import tempfile
import unittest

import ruamel.yaml.scalarstring

import tools.merge_data_sources

HEADER = "format: DDDF\nversion: 1\nlanguage: en\n"


class DictionaryLayoutTests(unittest.TestCase):

  def test_wrapped_plain_scalars_have_no_trailing_whitespace(self) -> None:
    sentences = [
        "Many teens abandon all chances of a successful future when they drop out of school.",
        "When you abolish something, you end it by making it invalid or illegal. You stop it.",
        "Words with  repeated spaces and Unicode punctuation — including 中文 — keep their content. " * 3,
        "A sentence with " + "lengthy" * 30 + " in the middle.",
    ]
    for sentence in sentences:
      with self.subTest(sentence=sentence):
        document = {
            "format": "DDDF",
            "version": 1,
            "language": "en",
            "entries": [{
                "headword": "example",
                "definition": sentence,
                "examples": [{
                    "text": sentence
                }]
            }],
        }
        original = copy.deepcopy(document)

        rendered = tools.merge_data_sources.render(document)
        restored = tools.merge_data_sources.yaml_codec().load(rendered)

        self.assertTrue(all(line == line.rstrip(" \t") for line in rendered.splitlines()), rendered)
        self.assertEqual(restored, original)
        self.assertEqual(tools.merge_data_sources.render(restored), rendered)

  def test_preserves_meaningful_whitespace_in_quoted_and_block_scalars(self) -> None:
    for scalar_type in (ruamel.yaml.scalarstring.LiteralScalarString, ruamel.yaml.scalarstring.FoldedScalarString,
                        ruamel.yaml.scalarstring.SingleQuotedScalarString,
                        ruamel.yaml.scalarstring.DoubleQuotedScalarString):
      with self.subTest(scalar_type=scalar_type):
        value = "First line with trailing spaces.  \nSecond line. \n"
        document = {"format": "DDDF", "version": 1, "entries": [{"headword": "example", "note": scalar_type(value)}]}
        original = copy.deepcopy(document)

        rendered = tools.merge_data_sources.render(document)
        restored = tools.merge_data_sources.yaml_codec().load(rendered)

        self.assertEqual(restored, original)
        self.assertEqual(tools.merge_data_sources.render(restored), rendered)

  def assert_stable_content(self, text: str) -> str:
    codec = tools.merge_data_sources.yaml_codec()
    document = codec.load(text)
    original = copy.deepcopy(document)

    rendered = tools.merge_data_sources.render(document)
    restored = codec.load(rendered)

    self.assertEqual(restored, original)
    self.assertEqual(tools.merge_data_sources.render(restored), rendered)
    self.assertEqual(tools.merge_data_sources.render(document), rendered)
    return rendered

  def test_merge_moves_inherited_separator_after_completed_part(self) -> None:
    codec = tools.merge_data_sources.yaml_codec()
    document = codec.load(HEADER + """entries:
  - headword: above
    parts_of_speech:
      - part_of_speech: adverb

      - part_of_speech: adjective
""")
    source = codec.load(HEADER + """entries:
  - headword: above
    parts_of_speech:
      - part_of_speech: adverb
        cefr: A1
""")

    tools.merge_data_sources.merge_documents(document, source, "a")
    rendered = tools.merge_data_sources.render(document)

    self.assertIn("part_of_speech: adverb\n        cefr: A1\n\n      - part_of_speech: adjective", rendered)
    self.assertEqual(self.assert_stable_content(rendered), rendered)

  def test_repairs_spacing_even_when_merge_does_not_change_data(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "words.a.yaml"
      text = HEADER + """entries:

  - headword: above

    parts_of_speech:
      - part_of_speech: adverb

        cefr: A1
"""
      path.write_text(text, encoding="utf-8")
      source = tools.merge_data_sources.yaml_codec().load(HEADER + "entries: []\n")

      rendered = tools.merge_data_sources.prepare_letter(path, source, "a")

      self.assertIsNotNone(rendered)
      assert rendered is not None
      self.assertEqual(self.assert_stable_content(text), rendered)
      path.write_text(rendered, encoding="utf-8")
      self.assertIsNone(tools.merge_data_sources.prepare_letter(path, source, "a"))

  def test_spaces_all_entity_collections_by_structure_not_first_key(self) -> None:
    for field in ("sources", "entries", "word_forms", "parts_of_speech", "senses", "examples"):
      with self.subTest(field=field):
        second_key = "id" if field == "sources" else "description"
        text = HEADER + f"""{field}:

  - note: first

    {second_key}: first entity
  - note: second

    {second_key}: second entity
"""

        rendered = self.assert_stable_content(text)

        self.assertIn(f"{field}:\n  - note: first\n    {second_key}: first entity\n\n  - note: second", rendered)
        self.assertNotIn("note: second\n\n", rendered)

  def test_keeps_header_scalar_lists_and_mapping_fields_adjacent(self) -> None:
    text = """entries:

  - headword: above
    part_of_speech: adverb

    cefr: A1
    vocabulary_lists:

      - oxford-opal

      - oxford-3000

    translations:

      zh-CN: 上方

      en: above
sources: []
translations:

  - zh-CN

  - en
language: en

version: 1

format: DDDF
"""

    rendered = self.assert_stable_content(text)

    self.assertTrue(rendered.startswith(HEADER + "translations:\n  - zh-CN\n  - en\n\nsources: []\n\nentries:\n"))
    self.assertIn("part_of_speech: adverb\n    cefr: A1", rendered)
    self.assertIn("vocabulary_lists:\n      - oxford-opal\n      - oxford-3000\n\n    translations:", rendered)
    self.assertIn("translations:\n      zh-CN: 上方\n      en: above", rendered)

  def test_preserves_comments_quotes_and_block_scalar_chomping(self) -> None:
    for marker in ("|", "|-", "|+", ">", ">-", ">+"):
      with self.subTest(marker=marker):
        text = "# Dictionary notes\n" + HEADER + f"""entries:
  # First entry
  - headword: apple # Keep this comment

    ipa: 'fruit'
    note: {marker} # Keep the scalar comment
      first paragraph

      second paragraph


    source_ids:
      - oxford # Keep this source comment

    parts_of_speech:
      - part_of_speech: noun # Keep this part comment

        cefr: A1

  # Second entry
  - headword: another
"""

        rendered = self.assert_stable_content(text)

        for comment in ("Dictionary notes", "First entry", "Keep this comment", "Keep the scalar comment",
                        "Keep this source comment", "Keep this part comment", "Second entry"):
          self.assertEqual(rendered.count(comment), 1)
        self.assertIn('ipa: "fruit"', rendered)
        self.assertIn("part_of_speech: noun # Keep this part comment\n        cefr: A1", rendered)

  def test_plain_and_loaded_documents_have_the_same_layout(self) -> None:
    text = HEADER + """sources: []
entries:
  - headword: apple
    word_forms:
      - form: apples
        kind: plural
      - form: apple
        kind: singular
    parts_of_speech:
      - part_of_speech: noun
        senses:
          - id: apple.1
            definition: First meaning.
            examples:
              - text: First example.
              - text: Another example.
          - id: apple.2
            definition: Second meaning.
        cefr: A1
"""
    codec = tools.merge_data_sources.yaml_codec()
    loaded = codec.load(text)

    def plain(value: object) -> object:
      if isinstance(value, dict):
        return {key: plain(child) for key, child in value.items()}
      if isinstance(value, list):
        return [plain(child) for child in value]
      return value

    rendered = tools.merge_data_sources.render(plain(loaded))

    self.assertEqual(rendered, self.assert_stable_content(text))
    self.assertIn("kind: plural\n\n      - form: apple", rendered)
    self.assertIn("kind: singular\n\n    parts_of_speech:", rendered)
    self.assertIn("text: First example.\n\n              - text: Another example.", rendered)
    self.assertIn("text: Another example.\n\n          - id: apple.2", rendered)
    self.assertIn("part_of_speech: noun\n        cefr: A1\n        senses:", rendered)


if __name__ == "__main__":
  unittest.main()
