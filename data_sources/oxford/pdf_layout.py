"""Layout measurements shared by Oxford's academic and phrase PDF lists."""

import collections.abc
import typing

import pdfplumber.page

BODY_FONT_SIZE = 9
FONT_SIZE_TOLERANCE = 0.1
COORDINATE_TOLERANCE = 2
CONTINUATION_INDENT_POINTS = 3
TEXT_TOLERANCE_POINTS = 1.5
COLUMN_STARTS = {
    3: (42.52, 216.60, 390.68),
    4: (42.52, 173.08, 303.64, 434.20),
}


def body_bottom(page: pdfplumber.page.Page) -> float:
  endings = page.search(r"OPAL has been created|© Oxford University Press")
  return min((match["top"] for match in endings), default=page.height)


def body_page(page: pdfplumber.page.Page, top: float = 0, bottom: float | None = None) -> pdfplumber.page.Page:
  bottom = body_bottom(page) if bottom is None else bottom
  return page.filter(lambda item: item["object_type"] == "char" and top <= item["top"] < bottom and abs(item[
      "size"] - BODY_FONT_SIZE) < FONT_SIZE_TOLERANCE)


def column_lines(page: pdfplumber.page.Page,
                 starts: tuple[float, ...]) -> collections.abc.Iterator[tuple[float, list[dict[str, typing.Any]]]]:
  edges = [start - COORDINATE_TOLERANCE for start in starts] + [page.width]

  for start, left, right in zip(starts, edges, edges[1:]):
    column = page.within_bbox((left, 0, right, page.height))
    yield start, column.extract_text_lines(x_tolerance=TEXT_TOLERANCE_POINTS)


def join_continuation(previous: str, following: str) -> str:
  return previous + ("" if previous.endswith("/") else " ") + following
