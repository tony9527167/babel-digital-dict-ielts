"""Fetch and parse all supported sources, merge entries, and build the dictionary."""

import json
import pathlib
import subprocess
import sys

if not __package__:
  sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import tools.paths

PATH_ROOT = tools.paths.PATH_ROOT


def main() -> int:
  steps: list[list[str]] = []
  sources = sorted(path for path in (PATH_ROOT / "data_sources").iterdir() if path.is_dir())
  for source in sources:
    if source.name == "wiktionary":
      steps.append(["tools/merge_data_sources.py", "data_sources/my-new-word/assets/", "--phrase-list"])

    path_config = source / "build.json"
    arguments = json.loads(path_config.read_text(encoding="utf-8")) if path_config.is_file() else {}
    for name in ("fetch.py", "parser.py"):
      script = source / name
      if script.is_file():
        steps.append([str(script.relative_to(PATH_ROOT)), *arguments.get(name, [])])

  steps.extend([
      ["tools/merge_data_sources.py", "--phrase-list"],
      ["tools/dddf_convert.py", "--output", "build/output.dddc"],
  ])

  for step in steps:
    print(f"\nRunning: {sys.executable} {' '.join(step)}", flush=True)
    result = subprocess.run([sys.executable, *step], cwd=PATH_ROOT, check=False)
    if result.returncode:
      return result.returncode

  return 0


if __name__ == "__main__":
  sys.exit(main())
