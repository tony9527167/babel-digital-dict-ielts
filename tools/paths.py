"""Repository-relative data and build locations shared by scripts."""

import pathlib

PATH_ROOT = pathlib.Path(__file__).resolve().parent.parent
PATH_ENTRIES = PATH_ROOT / "entries"
PATH_SOURCES = PATH_ROOT / "data_sources"
PATH_BUILD_OUTPUT = PATH_ROOT / "build" / "output.dddc"
PATH_OXFORD_ASSETS = PATH_SOURCES / "oxford" / "assets"
PATH_WIKTIONARY_ASSETS = PATH_SOURCES / "wiktionary" / "assets"
PATH_WIKTIONARY_SOURCE = PATH_WIKTIONARY_ASSETS / "simple-extract.jsonl"
