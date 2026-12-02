"""Source definitions, configurable ordering and merge regression tests."""

import copy
import unittest
import unittest.mock

import data_sources.metadata
import tools.merge_data_sources


class SourceMetadataTests(unittest.TestCase):

  def test_orders_groups_and_preserves_unknown_sources_and_metadata(self) -> None:
    document = {
        "sources": [
            {
                "id": "extra",
                "name": "First custom source"
            },
            {
                "id": "ecdict"
            },
            {
                "id": "chatgpt-6_1-sol"
            },
            {
                "id": "oxford",
                "name": "Custom Oxford name"
            },
            {
                "id": "default"
            },
            {
                "id": "other"
            },
        ]
    }

    data_sources.metadata.prepare_sources(document)

    self.assertEqual([source["id"] for source in document["sources"]],
                     ["default", "oxford", "chatgpt-6_1-sol", "ecdict", "extra", "other"])
    self.assertEqual(document["sources"][1]["name"], "Custom Oxford name")
    self.assertEqual(document["sources"][1]["license"], "Proprietary")
    self.assertNotIn("license", document["sources"][-1])

  def test_merge_uses_changed_order_even_without_matching_entries(self) -> None:
    target = {"sources": [{"id": "default"}, {"id": "oxford"}], "entries": []}
    definitions = copy.deepcopy(data_sources.metadata.SOURCES)

    with unittest.mock.patch.object(data_sources.metadata, "SOURCES_ORDER", ["oxford", "default"]):
      tools.merge_data_sources.merge_documents(target, {"entries": []}, "a")
      once = copy.deepcopy(target)
      tools.merge_data_sources.merge_documents(target, {"entries": []}, "a")

    self.assertEqual([source["id"] for source in target["sources"]], ["oxford", "default"])
    self.assertEqual(target, once)
    self.assertEqual(data_sources.metadata.SOURCES, definitions)

  def test_render_sorts_sources_without_changing_entry_references(self) -> None:
    document = {
        "sources": [{
            "id": "ecdict"
        }, {
            "id": "chatgpt-6_1-sol"
        }],
        "entries": [{
            "headword": "apple",
            "source_ids": ["ecdict", "chatgpt-6_1-sol"]
        }]
    }
    entries = copy.deepcopy(document["entries"])

    rendered = tools.merge_data_sources.render(document)

    self.assertLess(rendered.index("id: chatgpt-6_1-sol"), rendered.index("id: ecdict"))
    self.assertEqual(document["entries"], entries)


if __name__ == "__main__":
  unittest.main()
