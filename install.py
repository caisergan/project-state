#!/usr/bin/env python3
"""Install project-state for Claude Code and Codex on macOS, Linux and Windows. Needs Python 3.9+ and nothing else.

  install.py                       install for every agent found on this computer
  install.py --claude --codex      choose the agents yourself
  install.py --autoload            also load the saved state at the start of every session
  install.py --uninstall           remove everything this installer added (project notes stay)
"""
import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / "skills" / "project-state"
DEFAULT_COMMAND = "python3 ~/.claude/skills/project-state/scripts/state.py"    # the text used in the skill's files
HOME = Path.home()
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude")
CODEX = Path(os.environ.get("CODEX_HOME") or HOME / ".codex")
CLAUDE_SKILL = CLAUDE / "skills" / "project-state"
CODEX_SKILL = HOME / ".agents" / "skills" / "project-state"
STAMP = time.strftime("%Y%m%d-%H%M%S")

AGENTS_BLOCK = """<!-- project-state:start -->
## Project state

At the start of a session in a project, run `{command} brief --hook` once.
No output means there is no saved state: work normally and do not create any. Otherwise follow what it prints.
After changing the project, save as described in `{skill}` before your final reply.
<!-- project-state:end -->
"""
AGENTS_PATTERN = re.compile(
    r"(?:<!-- project-state:start -->\n)?## Project state\n\nAt the start of a session in a project, run .*?"
    r"before your final reply\.\n?(?:<!-- project-state:end -->\n?)?", re.S)


def python_name():
    """The command that starts Python 3.9+ from a shell on this computer."""
    for name in ("python", "py -3", "python3") if os.name == "nt" else ("python3", "python"):
        program, *args = name.split()
        found = shutil.which(program)
        if not found:
            continue
        check = [found, *args, "-c", "import sys; sys.exit(sys.version_info < (3, 9))"]
        try:
            # The Microsoft Store placeholder for python also exists on PATH, but fails here.
            if subprocess.run(check, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30).returncode == 0:
                return name
        except (OSError, subprocess.TimeoutExpired):
            pass
    sys.exit("Python 3.9 or newer was not found on PATH. Install it (on Windows tick 'Add python.exe to PATH') and retry.")


def shell_path(path):
    """A spelling of path that bash, zsh, PowerShell and cmd all accept."""
    if os.name == "nt":
        return '"{}"'.format(path.as_posix())
    try:
        inside = path.relative_to(HOME).as_posix()
        if shlex.quote(inside) == inside:
            return "~/" + inside
    except ValueError:
        pass
    return shlex.quote(str(path))


def contents(folder):
    return {f.relative_to(folder).as_posix(): f.read_bytes() for f in folder.rglob("*")
            if f.is_file() and "__pycache__" not in f.parts and f.name != ".DS_Store"}


def install_skill(target, python):
    command = "{} {}".format(python, shell_path(target / "scripts" / "state.py"))
    with tempfile.TemporaryDirectory() as tmp:
        new = Path(tmp) / "project-state"
        for name, data in contents(SOURCE).items():
            text = data.decode("utf-8").replace("\r\n", "\n").replace(DEFAULT_COMMAND, command)
            (new / name).parent.mkdir(parents=True, exist_ok=True)
            (new / name).write_bytes(text.encode("utf-8"))
        if target.is_symlink():
            target.unlink()
        elif target.exists():
            if contents(target) == contents(new):
                print("  skill is up to date: {}".format(target))
                return command
            # Outside the skills folder, so the old copy is not loaded as a second skill.
            old = target.parent.parent / "project-state-backup-{}".format(STAMP)
            shutil.move(str(target), str(old))
            print("  old version moved to {}".format(old))
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(new, target)
    print("  skill installed: {}".format(target))
    return command


def replace_file(path, text):
    """Write text, keeping a copy of what was there."""
    if path.exists():
        copy = path.with_name("{}.backup-{}".format(path.name, STAMP))
        shutil.copy2(path, copy)
        print("  backup: {}".format(copy))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


# --- Claude Code: a SessionStart hook in settings.json ----------------------------------------------------------------

def read_settings():
    path = CLAUDE / "settings.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text("utf-8-sig") or "{}")
        groups = data.get("hooks", {}).get("SessionStart", [])
        if not all(isinstance(h, dict) for g in groups for h in g.get("hooks", [])):
            raise ValueError("unexpected structure")
        return data
    except (ValueError, AttributeError, TypeError) as e:
        sys.exit("Could not read {} ({}). Nothing was changed.".format(path, e))


def is_ours(hook):
    command = str(hook.get("command", ""))
    return "project-state" in command and "state.py" in command


def set_hook(settings, command):
    """Put our hook in settings.json, or take it out when command is None."""
    before = json.dumps(settings)
    hooks = settings.setdefault("hooks", {})
    groups = []
    for group in hooks.get("SessionStart", []):
        kept = [h for h in group.get("hooks", []) if not is_ours(h)]
        if kept or not group.get("hooks"):
            groups.append(dict(group, hooks=kept) if "hooks" in group else group)
    if command:
        groups.append({"matcher": "startup|clear|compact",
                       "hooks": [{"type": "command", "command": command + " brief --hook", "timeout": 10}]})
    hooks["SessionStart"] = groups
    if not groups:
        del hooks["SessionStart"]
    if not hooks:
        del settings["hooks"]
    if json.dumps(settings) == before:
        print("  autoload hook: nothing to change")
        return
    replace_file(CLAUDE / "settings.json", json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    print("  autoload hook {}: {}".format("set" if command else "removed", CLAUDE / "settings.json"))


# --- Codex: a section in the global AGENTS.md -------------------------------------------------------------------------

def set_agents(command):
    path = CODEX / "AGENTS.md"
    old = path.read_text("utf-8-sig") if path.exists() else ""
    rest = AGENTS_PATTERN.sub("", old).rstrip()
    new = rest + "\n" if rest else ""
    if command:
        new += ("\n" if rest else "") + AGENTS_BLOCK.format(command=command, skill=(CODEX_SKILL / "SKILL.md").as_posix())
    if new == old or (not command and not AGENTS_PATTERN.search(old)):
        print("  autoload section: nothing to change")
    else:
        replace_file(path, new)
        print("  autoload section {}: {}".format("set" if command else "removed", path))
    override = CODEX / "AGENTS.override.md"
    if command and override.exists() and override.read_text("utf-8-sig").strip():
        print("  WARNING: {} exists, so Codex ignores AGENTS.md. Copy the 'Project state' section into it.".format(override))


def remove_skill(target):
    if target.is_symlink():
        target.unlink()
    elif target.exists():
        shutil.rmtree(target)
    else:
        print("  skill was not installed")
        return
    print("  skill removed: {}".format(target))


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--claude", action="store_true", help="install for Claude Code")
    ap.add_argument("--codex", action="store_true", help="install for Codex")
    ap.add_argument("--autoload", action="store_true", help="load the saved state at the start of every session")
    ap.add_argument("--uninstall", action="store_true", help="remove the skill and the autoload entries")
    a = ap.parse_args()
    chosen = a.claude or a.codex
    claude = a.claude if chosen else a.uninstall or CLAUDE.is_dir()
    codex = a.codex if chosen else a.uninstall or CODEX.is_dir()
    if not claude and not codex:
        sys.exit("Found neither {} nor {}. Choose with --claude or --codex.".format(CLAUDE, CODEX))
    settings = read_settings() if claude and (a.autoload or a.uninstall) else None    # fails before anything is changed

    if a.uninstall:
        if claude:
            print("Claude Code")
            remove_skill(CLAUDE_SKILL)
            set_hook(settings, None)
        if codex:
            print("Codex")
            remove_skill(CODEX_SKILL)
            set_agents(None)
        print("\nDone. Notes in your projects (.project-state/) were not touched.")
        return

    python = python_name()
    if not shutil.which("git"):
        print("WARNING: git was not found. Change tracking and code search need it.")
    if claude:
        print("Claude Code")
        command = install_skill(CLAUDE_SKILL, python)
        if a.autoload:
            set_hook(settings, command)
    if codex:
        print("Codex")
        command = install_skill(CODEX_SKILL, python)
        if a.autoload:
            set_agents(command)
    print("\nDone. Open a new session in a project and type:")
    if claude:
        print("  /project-state init    (Claude Code)")
    if codex:
        print("  $project-state init    (Codex)")


if __name__ == "__main__":
    main()
