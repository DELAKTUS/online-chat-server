import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


HOOK = Path(__file__).resolve().parent / "no-lazy-imports.py"


def run_hook(repo: Path, file_path: str) -> str:
    payload = {"cwd": str(repo), "tool_name": "Edit", "tool_input": {"file_path": file_path}}
    return subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True, check=True,
    ).stdout


class NoLazyImportsTests(unittest.TestCase):
    def test_blocks_only_new_function_level_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            git = ["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@t"]
            subprocess.run([*git, "init", "-q"], check=True)
            module = repo / "m.py"
            module.write_text("def old():\n    import os\n")
            subprocess.run([*git, "add", "m.py"], check=True)
            subprocess.run([*git, "commit", "-qm", "init"], check=True)

            self.assertEqual(run_hook(repo, "m.py"), "")

            module.write_text("def old():\n    import os\n\n\ndef new():\n    import sys\n")
            self.assertIn("m.py:6", json.loads(run_hook(repo, "m.py"))["reason"])

            (repo / "fresh.py").write_text("def f():\n    import os\n")
            self.assertIn("fresh.py:2", json.loads(run_hook(repo, "fresh.py"))["reason"])

            self.assertEqual(run_hook(repo, "notes.md"), "")


if __name__ == "__main__":
    unittest.main()
