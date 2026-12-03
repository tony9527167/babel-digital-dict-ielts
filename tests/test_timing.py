"""Tests for human-readable function timing."""

import io
import unittest
import unittest.mock

import tools.timing


class TimingTests(unittest.TestCase):

  def test_human_readable_durations(self):
    for seconds, expected in [(0, "0 ms"), (0.999, "999 ms"), (1, "1 secs"), (1.341, "1.341 secs"),
                              (59.999, "59.999 secs"), (60, "1 mins 0 secs"),
                              (123, "2 mins 3 secs")]:
      with self.subTest(seconds=seconds):
        self.assertEqual(tools.timing.format_duration(seconds), expected)

  def test_decorator_preserves_result_arguments_and_metadata(self):

    @tools.timing.time_i
    def add(value: int, *, extra: int) -> int:
      """Add two numbers."""
      return value + extra

    output = io.StringIO()
    with unittest.mock.patch("tools.timing.time.perf_counter", side_effect=[10, 11.341]):
      with unittest.mock.patch("sys.stderr", output):
        result = add(2, extra=3)

    self.assertEqual(result, 5)
    self.assertEqual(add.__name__, "add")
    self.assertEqual(add.__doc__, "Add two numbers.")
    self.assertEqual(output.getvalue(), "add 1.341 secs\n")

  def test_exceptions_are_preserved_and_timed(self):

    @tools.timing.time_it
    def fail() -> None:
      raise ValueError("original error")

    output = io.StringIO()
    with unittest.mock.patch("tools.timing.time.perf_counter", side_effect=[10, 133]):
      with unittest.mock.patch("sys.stderr", output):
        with self.assertRaisesRegex(ValueError, "original error"):
          fail()

    self.assertEqual(output.getvalue(), "fail 2 mins 3 secs\n")


if __name__ == "__main__":
  unittest.main()
