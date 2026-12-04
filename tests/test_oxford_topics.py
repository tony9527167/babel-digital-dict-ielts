"""Regression coverage for Oxford topic discovery, download and DDDF export."""

import pathlib
import tempfile
import unittest
import unittest.mock

import yaml

import data_sources.oxford.fetch
import data_sources.oxford.parser
import data_sources.oxford.topics
import data_sources.oxford.vocabulary

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


class TopicTests(unittest.TestCase):

  def test_hierarchy_filename_supports_directory_parsing_without_category_snapshot(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "topic.animals.birds.html"
      path.write_bytes((FIXTURES / "oxford-topic-birds.html").read_bytes())

      with unittest.mock.patch("sys.argv", ["parser.py", directory]):
        self.assertEqual(data_sources.oxford.parser.main(), 0)
      document = yaml.safe_load(path.with_suffix(".yaml").read_text(encoding="utf-8"))

      albatross = next(entry for entry in document["entries"] if entry["headword"] == "albatross")
      self.assertEqual(albatross["topics"], ["Animals - Birds"])
      self.assertNotIn("vocabulary_lists", albatross)
      wrong = path.with_name("2026.12.02.topic.culture.birds.html")
      wrong.write_bytes(path.read_bytes())
      with self.assertRaisesRegex(ValueError, "does not match page category"):
        data_sources.oxford.topics.parse_topic(wrong)

  def test_undated_topic_filename_supports_default_directory_parsing(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "topic.animals.animals.html"
      path.write_text('<h1>Animals</h1><li id="l2:animals:animals_example" data-hw="example"></li>', encoding="utf-8")

      with unittest.mock.patch.object(data_sources.oxford.parser, "PATH_ASSETS", pathlib.Path(directory)):
        with unittest.mock.patch("sys.argv", ["parser.py"]):
          self.assertEqual(data_sources.oxford.parser.main(), 0)
      document = yaml.safe_load(path.with_suffix(".yaml").read_text(encoding="utf-8"))

      self.assertEqual(document["entries"][0]["topics"], ["Animals"])
      self.assertNotIn("vocabulary_lists", document["entries"][0])
      self.assertTrue(path.with_suffix(".json").is_file())
      wrong = path.with_name("topic.culture.animals.html")
      wrong.write_bytes(path.read_bytes())
      with self.assertRaisesRegex(ValueError, "does not match page category"):
        data_sources.oxford.topics.parse_topic(wrong)

  def test_real_birds_page_exports_parent_and_child_topics(self) -> None:
    page = data_sources.oxford.topics.read_page((FIXTURES / "oxford-topic-birds.html").read_text(encoding="utf-8"),
                                                require_entries=True)

    document = data_sources.oxford.parser.build_source(page.entries)
    albatross = next(entry for entry in document["entries"] if entry["headword"] == "albatross")

    self.assertEqual(albatross["topics"], ["Animals - Birds"])
    self.assertTrue(all(entry["topics"] == ["Animals - Birds"] for entry in document["entries"]))

  def test_index_includes_all_eighteen_categories_and_animals_children(self) -> None:
    index = data_sources.oxford.topics.read_page((FIXTURES / "oxford-topics.html").read_text(encoding="utf-8"))
    categories = data_sources.oxford.topics.navigation_pages(index)
    animals = data_sources.oxford.topics.read_page((FIXTURES / "oxford-topic-animals.html").read_text(encoding="utf-8"))

    self.assertEqual(len(categories), len(data_sources.oxford.vocabulary.TOPIC_CATEGORIES))
    self.assertIn(data_sources.oxford.topics.TOPICS_URL + "category/animals_1", categories)
    self.assertIn(data_sources.oxford.topics.TOPICS_URL + "category/appearance_1", categories)
    self.assertIn(data_sources.oxford.topics.TOPICS_URL + "birds", data_sources.oxford.topics.navigation_pages(animals))

  def test_rejects_unknown_parent_and_deduplicates_identical_child(self) -> None:
    with self.assertRaisesRegex(ValueError, "Unknown Oxford topic category"):
      data_sources.oxford.topics.read_page('<h1>Birds</h1><li id="l2:unknown:birds_example" data-hw="example"></li>',
                                           require_entries=True)

    page = data_sources.oxford.topics.read_page(
        '<h1>Animals</h1><li id="l2:animals:animals_example" data-hw="example"></li>', require_entries=True)

    self.assertEqual(page.entries[0].get("topics"), ["Animals"])

  def test_real_topic_export_retains_topics_levels_and_parts(self) -> None:
    with tempfile.TemporaryDirectory() as directory:
      path = pathlib.Path(directory) / "2026-12-02.Oxford-Topic-cooking-and-eating.html"
      path.write_bytes((FIXTURES / "oxford-topic-words.html").read_bytes())

      entries = data_sources.oxford.topics.parse_topic(path)
      data_sources.oxford.parser.write_results(path, entries)
      document = yaml.safe_load(path.with_suffix(".yaml").read_text(encoding="utf-8"))

      self.assertEqual(len(entries), 530)
      self.assertEqual(entries[0].get("subtopics"), ["diet"])
      word = document["entries"][0]
      self.assertEqual(word["headword"], "abstain")
      self.assertEqual(word["topics"], ["Food and drink - Cooking and eating"])
      self.assertEqual(word["parts_of_speech"], [{"part_of_speech": "verb", "cefr": "C2"}])
      self.assertNotIn("vocabulary_lists", word)
      self.assertTrue(all(word["topics"] == ["Food and drink - Cooking and eating"] for word in document["entries"]))

      with unittest.mock.patch("sys.argv", ["parser.py", str(path)]):
        self.assertEqual(data_sources.oxford.parser.main(), 0)

      path.rename(path.with_name("topic.food-and-drink.cooking-and-eating.html"))
      with unittest.mock.patch("sys.argv", ["parser.py", directory]):
        self.assertEqual(data_sources.oxford.parser.main(), 0)

  def test_navigation_canonicalizes_filters_and_excludes_other_sites(self) -> None:
    page = data_sources.oxford.topics.read_page((FIXTURES / "oxford-topic-category.html").read_text(encoding="utf-8"))
    page.links.extend(["https://example.com/topic/food", "/definition/english/food", "/us/topic/food"])

    self.assertEqual(
        data_sources.oxford.topics.navigation_pages(page),
        [data_sources.oxford.topics.TOPICS_URL + name for name in ["cooking-and-eating", "drinks", "food"]])
    index = data_sources.oxford.topics.read_page((FIXTURES / "oxford-topics.html").read_text(encoding="utf-8"))
    self.assertIn(data_sources.oxford.topics.TOPICS_URL + "category/food-and-drink",
                  data_sources.oxford.topics.navigation_pages(index))

  def test_fetch_follows_navigation_once_and_rejects_invalid_download(self) -> None:
    root = data_sources.oxford.topics.TOPICS_URL
    pages = {
        root: b'<a href="/topic/category/food-and-drink">Food</a>',
        root + "category/food-and-drink": b'<h1>Food and drink</h1><a href="/topic/cooking-and-eating">Cooking</a>'
        b'<a href="/topic/cooking-and-eating?sublist=diet_t">Diet</a>',
        root + "cooking-and-eating": (FIXTURES / "oxford-topic-words.html").read_bytes()
    }
    with tempfile.TemporaryDirectory() as directory:
      output = pathlib.Path(directory)
      with unittest.mock.patch.object(data_sources.oxford.fetch, "download_content",
                                      side_effect=pages.__getitem__) as get:
        data_sources.oxford.fetch.fetch_topics(output)

      self.assertEqual(get.call_count, 3)
      self.assertEqual(len(list(output.glob("*.html"))), 1)
      snapshot = output / "topic.food-and-drink.cooking-and-eating.html"
      self.assertTrue(snapshot.read_bytes())
      snapshot.unlink()
      pages[root + "cooking-and-eating"] = b"<html>Access denied</html>"

      with unittest.mock.patch.object(data_sources.oxford.fetch, "download_content", side_effect=pages.__getitem__):
        with self.assertRaises(ValueError):
          data_sources.oxford.fetch.fetch_topics(output)

      self.assertFalse(snapshot.exists())

  def test_fetch_skips_existing_topic_before_downloading(self) -> None:
    root = data_sources.oxford.topics.TOPICS_URL
    pages = {
        root: b'<a href="/topic/category/animals_1">Animals</a>',
        root + "category/animals_1": b'<h1>Animals</h1><a href="/topic/birds">Birds</a>'
    }
    with tempfile.TemporaryDirectory() as directory:
      output = pathlib.Path(directory)
      path = output / "topic.animals.birds.html"
      path.write_bytes((FIXTURES / "oxford-topic-birds.html").read_bytes())

      with unittest.mock.patch.object(data_sources.oxford.fetch, "download_content",
                                      side_effect=pages.__getitem__) as get:
        data_sources.oxford.fetch.fetch_topics(output)

      self.assertEqual(get.call_count, 2)
      self.assertEqual(list(output.glob("*.html")), [path])
      self.assertEqual(len(list((output / "navigation").glob("*.html"))), 2)

      with unittest.mock.patch.object(data_sources.oxford.fetch,
                                      "download_content",
                                      side_effect=AssertionError("Unexpected network request")):
        data_sources.oxford.fetch.fetch_topics(output)

  def test_rejects_invalid_topic_pages(self) -> None:
    with self.assertRaises(ValueError):
      data_sources.oxford.topics.read_page("<html>Access denied</html>")
    with self.assertRaises(ValueError):
      data_sources.oxford.topics.read_page('<h1>Food</h1>', require_entries=True)

  def test_non_grammatical_labels_stay_in_json(self) -> None:
    page = data_sources.oxford.topics.read_page(
        '<h1>Language</h1><ul><li id="l2:communication:language_example" data-hw="example">'
        '<span class="pos">abbreviation</span></li></ul>',
        require_entries=True)

    self.assertEqual(page.entries[0].get("word_class"), "abbreviation")
    self.assertEqual(page.entries[0]["pos"], [])
    word = data_sources.oxford.parser.build_source(page.entries)["entries"][0]
    self.assertEqual(word["topics"], ["Communication - Language"])
    self.assertNotIn("parts_of_speech", word)
