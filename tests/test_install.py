"""install.py in a throwaway home folder whose name has a space and non-English letters."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_COMMAND = "python3 ~/.claude/skills/project-state/scripts/state.py"


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / "Ayşe Yıldız"
        self.home.mkdir()
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home), PYTHONDONTWRITEBYTECODE="1")
        for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME"):
            self.env.pop(name, None)
        self.settings = self.home / ".claude" / "settings.json"
        self.agents = self.home / ".codex" / "AGENTS.md"
        self.claude_skill = self.home / ".claude" / "skills" / "project-state"
        self.codex_skill = self.home / ".agents" / "skills" / "project-state"

    def install(self, *args, code=0):
        r = subprocess.run([sys.executable, str(ROOT / "install.py"), *args], env=self.env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT)
        out = r.stdout.decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(r.returncode, code, out)
        return out

    def shells(self, command):
        """The command as every shell an agent may use on this system would run it."""
        if os.name != "nt":
            return [["sh", "-c", command]] + ([["bash", "-c", command]] if shutil.which("bash") else [])
        git_bash = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git" / "bin" / "bash.exe"
        self.assertTrue(git_bash.exists(), "Git Bash is needed for this test")
        found = [["powershell", "-NoProfile", "-Command", command], [str(git_bash), "-c", command]]
        return found + ([["pwsh", "-NoProfile", "-Command", command]] if shutil.which("pwsh") else [])

    def test_installed_commands_run_in_every_shell(self):
        self.install("--claude", "--codex", "--autoload")
        project = self.home / "my shop"
        project.mkdir()
        hook = json.loads(self.settings.read_text("utf-8"))["hooks"]["SessionStart"][0]["hooks"][0]["command"]
        agents = self.agents.read_text("utf-8").split("run `")[1].split("`")[0]
        for command in (hook, agents):
            base = command.replace(" brief --hook", "")
            for n, shell in enumerate(self.shells(base + " init")):
                shutil.rmtree(project / ".project-state", ignore_errors=True)
                note = "Next: ğüşıöç {}".format(n)
                save = self.shells(base + " save --log \"done\" --note \"{}\" --note 'Open: none'".format(note))[n]
                brief = self.shells(command)[n]
                for step in (shell, save, brief):
                    r = subprocess.run(step, cwd=project, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                    self.assertEqual(r.returncode, 0, (step, r.stdout))
                out = r.stdout.decode("utf-8")
                self.assertIn("Open: none", out, step)
                self.assertIn("find <words>", out, step)
                self.assertIn(base, out, step)              # the printed instructions name a command that works here
                saved = (project / ".project-state" / "now" / "main.md").read_text("utf-8")
                self.assertIn(note, saved, step)

    def test_each_agent_gets_its_own_paths(self):
        self.install("--codex")
        self.assertFalse(self.claude_skill.exists())
        self.assertFalse(self.agents.exists())              # no --autoload, so no global instructions
        text = (self.codex_skill / "SKILL.md").read_text("utf-8")
        self.assertIn(".agents/skills/project-state/scripts/state.py", text)
        self.assertNotIn(DEFAULT_COMMAND, text)
        self.assertTrue(text.startswith("---\nname: project-state\n"))

    def test_detects_installed_agents(self):
        self.assertIn("Found neither", self.install(code=1))
        (self.home / ".codex").mkdir()
        self.install()
        self.assertTrue(self.codex_skill.exists())
        self.assertFalse(self.claude_skill.exists())

    def test_keeps_existing_settings_and_can_be_repeated(self):
        mine = {"theme": "dark", "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "echo ğ"}]}], "Stop": []}}
        self.settings.parent.mkdir()
        self.settings.write_text(json.dumps(mine), "utf-8")
        self.agents.parent.mkdir()
        self.agents.write_text("# My rules\n\nBe brief.\n", "utf-8")
        self.install("--autoload")
        first = (self.settings.read_text("utf-8"), self.agents.read_text("utf-8"))
        data = json.loads(first[0])
        self.assertEqual(data["theme"], "dark")
        self.assertEqual(data["hooks"]["SessionStart"][0], mine["hooks"]["SessionStart"][0])
        self.assertEqual(len(data["hooks"]["SessionStart"]), 2)
        self.assertTrue(first[1].startswith("# My rules\n\nBe brief.\n\n<!-- project-state:start -->"))

        self.assertIn("up to date", self.install("--autoload"))
        self.assertEqual(first, (self.settings.read_text("utf-8"), self.agents.read_text("utf-8")))
        self.assertEqual(len(list(self.settings.parent.glob("settings.json.backup-*"))), 1)

        self.install("--uninstall")
        self.assertEqual(json.loads(self.settings.read_text("utf-8")), mine)
        self.assertEqual(self.agents.read_text("utf-8"), "# My rules\n\nBe brief.\n")
        self.assertFalse(self.claude_skill.exists() or self.codex_skill.exists())

    def test_changed_skill_is_backed_up(self):
        self.install("--claude")
        (self.claude_skill / "SKILL.md").write_text("mine", "utf-8")
        self.assertIn("old version moved", self.install("--claude"))
        backup = next((self.home / ".claude").glob("project-state-backup-*"))
        self.assertEqual((backup / "SKILL.md").read_text("utf-8"), "mine")

    def test_broken_settings_stop_the_install(self):
        self.settings.parent.mkdir()
        self.settings.write_text("{broken", "utf-8")
        self.assertIn("Nothing was changed", self.install("--claude", "--autoload", code=1))
        self.assertFalse(self.claude_skill.exists())
        self.assertEqual(self.settings.read_text("utf-8"), "{broken")

    def test_override_file_is_reported(self):
        (self.home / ".codex").mkdir()
        (self.home / ".codex" / "AGENTS.override.md").write_text("x", "utf-8")
        self.assertIn("WARNING", self.install("--codex", "--autoload"))


if __name__ == "__main__":
    unittest.main()
