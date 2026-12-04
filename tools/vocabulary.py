"""Shared vocabulary levels and import policy."""

CEFR_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")


def exclude_headword(headword: str) -> bool:
  """Exclude single-character labels from source imports."""
  return len(headword) < 2
