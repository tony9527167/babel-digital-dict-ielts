"""Transfer and publish source snapshots without leaving partial files."""

import collections.abc
import contextlib
import pathlib
import tempfile
import typing

DOWNLOAD_TIMEOUT_SECONDS = 60
CHUNK_BYTES = 1024 * 1024


@contextlib.contextmanager
def snapshot(destination: pathlib.Path) -> collections.abc.Iterator[pathlib.Path]:
  """Publish a temporary snapshot only after writing and validation succeed."""
  temporary_path: pathlib.Path | None = None
  try:
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".tmp", delete=False) as temporary:
      temporary_path = pathlib.Path(temporary.name)

    yield temporary_path
    temporary_path.replace(destination)
  finally:
    if temporary_path is not None:
      temporary_path.unlink(missing_ok=True)


def copy_response(response: typing.Any, output: typing.BinaryIO) -> int:
  """Stream a response and verify its declared transfer length, when present."""
  size = 0
  while chunk := response.read(CHUNK_BYTES):
    output.write(chunk)
    size += len(chunk)

  expected = response.headers.get("Content-Length")
  if expected is not None and size != int(expected):
    raise ValueError("incomplete download")

  return size


def replace_download(content: bytes, destination: pathlib.Path) -> None:
  with snapshot(destination) as temporary_path:
    temporary_path.write_bytes(content)
