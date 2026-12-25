"""state.py, run the way an agent runs it: as a separate process inside a throwaway project."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "project-state" / "scripts" / "state.py"
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_GLOBAL": os.devnull}
STATE = """# shop

## What it is
A small shop.

## Map
Orders
- `src/orders/export.ts`: CSV export, buildRows()
- `src/app.ts`: entry point

## Traps
- app.ts must load before orders
"""
EXPORT = "export function buildRows(\n  orders: Order[],\n): Row[] {\n  return orders.map(toRow)\n}\n\nconst migrate = 1\n"


class StateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.repo = self.tmp / "shop"
        self.repo.mkdir()

    def git(self, *args, cwd=None):
        subprocess.run(["git", *args], cwd=cwd or self.repo, env=dict(os.environ, **GIT_ENV), check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def run_state(self, *args, cwd=None, stdin="", code=0):
        r = subprocess.run([sys.executable, "-B", str(SCRIPT), *args], cwd=cwd or self.repo, input=stdin.encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = r.stdout.decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(r.returncode, code, out)
        return out

    def write(self, name, text, root=None):
        path = (root or self.repo) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8")

    def project(self):
        self.git("init", "-q", "-b", "main")
        self.write("src/orders/export.ts", EXPORT)
        self.write("src/app.ts", "start()\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "first")
        self.run_state("init")
        self.write(".project-state/STATE.md", STATE)

    def test_no_state_is_silent_for_the_hook(self):
        self.assertEqual(self.run_state("brief", "--hook"), "")
        self.assertIn("No project state", self.run_state("brief"))

    def test_init_is_invisible_to_git_and_keeps_existing_notes(self):
        self.project()
        status = subprocess.run(["git", "status", "--short"], cwd=self.repo, stdout=subprocess.PIPE).stdout
        self.assertEqual(status, b"")
        self.assertIn("Kept the existing", self.run_state("init"))
        self.assertIn("A small shop.", self.run_state("brief"))

    def test_only_changes_after_the_save_are_listed(self):
        self.project()
        self.write("src/app.ts", "start()\ndirty\n")
        self.write("new.ts", "1\n")
        self.run_state("save", "--log", "Set up", "--note", "Next: PDF")
        self.assertIn("No files changed since", self.run_state("brief"))

        self.write("src/orders/export.ts", EXPORT + "// more\n")
        self.git("commit", "-qam", "change export")
        (self.repo / "new.ts").unlink()
        self.write("src/ü dir/a b.ts", "1\n")
        out = self.run_state("brief", cwd=self.repo / "src" / "orders")
        self.assertIn("1 new commit(s)", out)
        self.assertIn("* src/orders/export.ts (modified)", out)
        self.assertIn("  new.ts (reverted or removed)", out)
        self.assertIn("  src/ü dir/a b.ts (untracked)", out)
        self.assertNotIn("src/app.ts (", out)              # committed exactly as it was when saved

    def test_notes_in_any_language_from_arguments_and_stdin(self):
        self.project()
        self.run_state("save", "--log", "Çıktı eklendi", "--note", "Sıradaki: ğüşıöç", "--note", "Açık: €")
        out = self.run_state("brief")
        self.assertIn("Sıradaki: ğüşıöç\nAçık: €", out)
        self.assertIn("Çıktı eklendi", out)
        self.run_state("save", "--log", "again", "--note", "-", stdin="Doing: 日本語\nNext: x\n")
        self.assertIn("Doing: 日本語\nNext: x", self.run_state("brief"))
        self.run_state("save", "--log", "no new note")
        self.assertIn("Doing: 日本語", self.run_state("brief"))

    def test_worktrees_share_notes_but_not_the_now_note(self):
        self.project()
        self.run_state("save", "--log", "main work", "--note", "Next: main thing")
        tree = self.tmp / "wt"
        self.git("worktree", "add", "-q", str(tree), "-b", "feat/pdf")
        self.assertIn("(on branch main)", self.run_state("brief", cwd=tree))
        self.run_state("save", "--log", "pdf work", "--note", "Doing: pdf", cwd=tree)
        self.assertFalse((tree / ".project-state").exists())
        self.assertIn("Doing: pdf", self.run_state("brief", cwd=tree))
        out = self.run_state("brief")
        self.assertIn("Next: main thing", out)
        self.assertIn("feat/pdf", out)

    def test_find_returns_notes_ranges_and_files(self):
        self.project()
        out = self.run_state("find", "rows", "export")
        self.assertIn("- `src/orders/export.ts`: CSV export", out)
        self.assertIn("src/orders/export.ts:1-5 export function buildRows(", out)
        self.assertIn("app.ts must load", self.run_state("find", "traps"))
        self.assertIn("No code matches", self.run_state("find", "rate"))     # "migrate" is not a hit for "rate"

    def test_large_state_is_indexed_and_the_budget_is_reported(self):
        self.project()
        self.write(".project-state/STATE.md", STATE + "".join("- trap number {} in some file\n".format(i) for i in range(90)))
        self.assertIn("Over budget", self.run_state("save", "--log", "big"))
        out = self.run_state("brief")
        self.assertIn("On file, load with `find`: Map (3: Orders); Traps (91)", out)
        self.assertNotIn("trap number 5", out)

    def test_project_without_git_folder(self):
        self.write("pkg/load.py", "def load_data(x):\n    return x\n")
        self.run_state("init")
        self.run_state("save", "--log", "start", "--note", "Next: x")
        time.sleep(1.1)
        self.write("pkg/other.py", "x = 1\n")
        self.write("node_modules/z.js", "x\n")
        out = self.run_state("brief", cwd=self.repo / "pkg")
        self.assertIn("pkg/other.py (modified)", out)
        self.assertNotIn("node_modules", out)
        self.assertIn("pkg/load.py:1-2 def load_data(x):", self.run_state("find", "load"))

    def test_lost_commit_and_wrong_use_are_explained(self):
        self.project()
        self.run_state("save", "--log", "x")
        stamp = self.repo / ".project-state" / "now" / "main.json"
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, stdout=subprocess.PIPE).stdout.decode().strip()
        stamp.write_text(stamp.read_text("utf-8").replace(head, "0" * 40), "utf-8")
        self.assertIn("no longer exists", self.run_state("brief"))
        self.assertIn("--log", self.run_state("save", code=2))
        self.assertIn("find needs", self.run_state("find", code=1))
        self.assertIn("Refusing", self.run_state("init", "--dir", str(Path.home()), code=1))


if __name__ == "__main__":
    unittest.main()
