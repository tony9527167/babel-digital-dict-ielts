"""Print function execution times in a compact, human-readable format."""

import functools
import sys
import time
import typing

MILLISECONDS_PER_SECOND = 1000
SECONDS_PER_MINUTE = 60
PARAMETERS = typing.ParamSpec("PARAMETERS")
RESULT = typing.TypeVar("RESULT")


def format_duration(seconds: float) -> str:
  milliseconds = round(seconds * MILLISECONDS_PER_SECOND)
  if milliseconds < MILLISECONDS_PER_SECOND:
    return f"{milliseconds} ms"

  if milliseconds < SECONDS_PER_MINUTE * MILLISECONDS_PER_SECOND:
    return f"{milliseconds / MILLISECONDS_PER_SECOND:g} secs"

  minutes, remainder = divmod(milliseconds // MILLISECONDS_PER_SECOND, SECONDS_PER_MINUTE)
  return f"{minutes} mins {remainder} secs"


def time_it(function: typing.Callable[PARAMETERS, RESULT]) -> typing.Callable[PARAMETERS, RESULT]:
  """Report elapsed time to stderr, including when the wrapped function raises."""

  @functools.wraps(function)
  def timed(*args: PARAMETERS.args, **kwargs: PARAMETERS.kwargs) -> RESULT:
    started = time.perf_counter()
    try:
      return function(*args, **kwargs)
    finally:
      elapsed = time.perf_counter() - started
      print(f"{function.__name__} {format_duration(elapsed)}", file=sys.stderr, flush=True)

  return timed


time_i = time_it
