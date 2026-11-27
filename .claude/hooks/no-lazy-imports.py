import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


# None: the file is untracked, so every line is new.
def added_lines(path: Path) -> set[int] | None:
    git = ["git", "-C", str(path.parent)]
    tracked = subprocess.run([*git, "ls-files", "--error-unmatch", path.name], capture_output=True)
    if tracked.returncode != 0:
        return None
    diff = subprocess.run([*git, "diff", "-U0", "HEAD", "--", path.name], capture_output=True, text=True)
    lines: set[int] = set()
    for start, count in re.findall(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", diff.stdout, re.M):
        lines.update(range(int(start), int(start) + int(count or 1)))
    return lines


def violations(path: Path) -> list[str]:
    result = subprocess.run(
        ["ruff", "check", "--isolated", "--select", "PLC0415", "--output-format", "json", str(path)],
        capture_output=True, text=True,
    )
    new = added_lines(path)
    return [
        f"{path}:{item['location']['row']}"
        for item in json.loads(result.stdout or "[]")
        if new is None or item["location"]["row"] in new
    ]


def main() -> None:
    payload = json.load(sys.stdin)
    file_path = payload["tool_input"].get("file_path", "")
    path = Path(payload["cwd"], file_path).resolve()
    if path.suffix != ".py" or not path.is_file() or shutil.which("ruff") is None:
        return
    found = violations(path)
    if found:
        print(json.dumps({
            "decision": "block",
            "reason": "K012: move these imports to the module top (fix a circular import by "
                      "restructuring, never with a function-level import): " + ", ".join(found),
        }))


if __name__ == "__main__":
    main()
