# project-state

[![tests](https://github.com/caisergan/project-state/actions/workflows/test.yml/badge.svg)](https://github.com/caisergan/project-state/actions/workflows/test.yml)

**English** · [Türkçe](README.tr.md)

A skill for **Claude Code** and **Codex** that remembers where your project stands, so a new session does not have to read
the repo again to find out.

It keeps a few short notes inside each project: a map of the code, decisions, traps, and where the work stopped. A new
session loads a small summary of them, plus the list of files that changed since they were written. Claude Code and Codex
share the same notes, so one can continue where the other stopped.

- Works on **macOS, Linux and Windows**
- Needs only **Python 3.9+** and **git**, no packages
- Notes stay on your computer and out of your commits

## Contents

- [What it looks like](#what-it-looks-like)
- [Install](#install): [macOS and Linux](#macos-and-linux) · [Windows](#windows) · [let your agent do it](#let-your-agent-do-it) · [by hand](#by-hand)
- [Use](#use)
- [How it works](#how-it-works)
- [How much it saves](#how-much-it-saves)
- [Update and uninstall](#update-and-uninstall)
- [Troubleshooting](#troubleshooting)
- [Development](#development)

## What it looks like

You open a new session and ask "where were we?". The agent already has this:

```text
# shop
Online shop for a small bakery. TypeScript, Express, PostgreSQL.
On file, load with `find`: Run / test / build (2); Map (5: Orders, Accounts); Decisions (1); Traps (3)
## Now
Doing: order export (CSV done, PDF not started)
Next: PDF export in src/orders/export.ts, reuse buildRows()
Open: include cancelled orders? Not decided yet.
## Recent work
- 2026-12-25 03:49 [main f2ba931d3] Added CSV export to the orders page
## Since the last save
1 new commit(s):
  77c401d Fix totals in export
1 file(s) changed since (* = named in STATE.md, its line may be stale):
* src/orders/export.ts (modified)
```

To locate something, it asks once and gets the matching notes together with exact line ranges, instead of opening whole
files:

```text
$ state.py find export rows
- `src/orders/export.ts`: CSV export, `buildRows()`
Definitions:
src/orders/export.ts:3-6 export interface ExportRow {
src/orders/export.ts:8-11 export async function buildRows(from: Date): Promise<ExportRow[]> {
```

## Install

You need [Python 3.9+](https://www.python.org/downloads/), [git](https://git-scm.com/downloads) (2.31 or newer), and Claude
Code, Codex or both.

### macOS and Linux

```bash
git clone https://github.com/caisergan/project-state.git
cd project-state
python3 install.py --autoload
```

### Windows

In PowerShell:

```powershell
git clone https://github.com/caisergan/project-state.git
cd project-state
python install.py --autoload
```

If `python` is not found, try `py install.py --autoload`. If that fails too, install Python from
[python.org](https://www.python.org/downloads/) and tick **Add python.exe to PATH**.

### Options

The installer sets up every agent it finds on your computer.

| Option | What it does |
|---|---|
| `--autoload` | Loads the summary at the start of every session. Recommended. Without it the agent has to call the skill first. |
| `--claude` | Install for Claude Code only |
| `--codex` | Install for Codex only |
| `--claude --codex` | Install for both, even if one was not found |
| `--uninstall` | Remove everything the installer added |

### What it changes on your computer

| | Claude Code | Codex |
|---|---|---|
| Skill | `~/.claude/skills/project-state/` | `~/.agents/skills/project-state/` |
| With `--autoload` | a `SessionStart` hook in `~/.claude/settings.json` | a marked section in `~/.codex/AGENTS.md` |

Your other settings stay as they are, and a file is backed up next to the original before it is changed. If `settings.json`
cannot be read, the installer stops without changing anything. `CLAUDE_CONFIG_DIR` and `CODEX_HOME` are respected. In
projects without notes, autoload prints nothing.

### Let your agent do it

Paste this into Claude Code or Codex:

```text
Install the project-state skill from https://github.com/caisergan/project-state.
Clone it into a temporary folder and read install.py before you run it. Then run it with --autoload
(python3 on macOS and Linux, python or py on Windows). It writes to my home folder, so ask me for
permission if you need it. Show me its output and delete the temporary folder. Do not set up any
project yet.
```

### By hand

On macOS or Linux you can copy the folder yourself for Claude Code:

```bash
mkdir -p ~/.claude/skills
cp -R skills/project-state ~/.claude/skills/
```

For Codex and for Windows, use the installer: it writes the right Python command and path into the skill.

## Use

**1. Set up a project once.** Open a new session in the project and type:

| Claude Code | Codex |
|---|---|
| `/project-state init` | `$project-state init` |

The agent reads about ten key files and writes the first notes. This took about a minute on a 336-file project.

**2. Work as usual.** Say "continue" or "where were we?" whenever you come back.

**3. Saving happens by itself.** The agent is told to save after work that changed the project. You can ask for it with
`/project-state save` or `$project-state save`.

The notes are plain Markdown, so you can read and correct them at any time.

## How it works

Everything lives in one folder in your project:

```text
your-project/
└── .project-state/
    ├── STATE.md         what it is, how to run it, code map, decisions, traps (max. 80 lines)
    ├── LOG.md           one line per finished piece of work
    ├── now/<branch>.md  what is half done, the next step, open questions (max. 12 lines)
    └── .gitignore       makes git ignore the folder
```

- **Small start.** Only the summary, the now note, the last three log lines and the changes are loaded. Longer notes are
  looked up when they are needed.
- **It knows when notes are old.** Each save records the commit and any uncommitted files. The next session sees what
  changed since, and files the map mentions are marked with `*`. Without git it goes by file times.
- **Branches and worktrees.** Each branch has its own now note. Linked worktrees share the notes of the main checkout.
- **Code wins.** The agent is told to trust the code over the notes, and to fix a note that is wrong.

The agent uses four commands, which you can also run yourself with `python3 <skill folder>/scripts/state.py`:

| Command | |
|---|---|
| `init` | Create the notes folder and print an outline of the repo |
| `brief` | Print the summary and what changed |
| `find <words>` | Search notes and code; answers with `path:start-end` |
| `save --log "…" --note "…"` | Record the work and mark the notes as current |

### Notes on another computer, or shared with a team

The notes are not in git, so `git clone` does not bring them. Copy the `.project-state/` folder to the same project on the
other computer, or run `init` there. To share them through git instead, delete `.project-state/.gitignore` and commit the
folder. Read the notes before you do: they may say more about the project than you want to publish.

## How much it saves

Measured with Claude Code on a TypeScript project with 336 files, with autoload on:

| | Without | With |
|---|---|---|
| "Where were we?": tokens read | 20,343 | 548 |
| "Where were we?": tool calls | 7 | 0 |
| "Where were we?": time | 15 s | 5 s |
| "Which files must change for X?": tokens read, average of 4 sessions | 43,400 | 38,200 |

The large gain is in coming back to a project. For actual code changes the gain is small and varies between sessions,
because the agent still has to read the code it works on. "Tokens read" leaves out the fixed part every session starts
with, about 30,000 tokens here. The "Where were we?" rows come from one session each, so treat the numbers as an indication.

## Update and uninstall

```bash
cd project-state
git pull
python3 install.py --autoload      # Windows: python install.py --autoload
```

If you edited the installed skill, your version is moved to a backup folder first.

```bash
python3 install.py --uninstall     # Windows: python install.py --uninstall
```

This removes the skill, the hook and the `AGENTS.md` section. Notes in your projects stay. Delete a project's
`.project-state/` folder if you no longer want them.

## Troubleshooting

**The skill does not show up.** Open a new session; skills are read at the start.

**Windows: "Python was not found".** That is the Microsoft Store placeholder. Install Python from python.org with **Add
python.exe to PATH** ticked, open a new terminal and run the installer again.

**You moved or reinstalled Python.** Run the installer again. It writes the Python command into the skill.

**Codex asks for permission to save.** Its sandbox only lets it write to the current folder. In a linked worktree the notes
live in the main checkout, so approve the command.

**Codex does not load the notes by itself.** If `~/.codex/AGENTS.override.md` exists, Codex ignores `AGENTS.md`. Copy the
"Project state" section into the override file.

**"That commit no longer exists".** The history was rewritten after the last save, for example by a rebase. The next save
fixes it.

**ChatGPT in the browser.** It cannot see your files, so the skill does not work there.

## Development

```text
skills/project-state/
├── SKILL.md             what the agent reads
├── references/init.md   read only while setting up a project
└── scripts/state.py     brief, find, init, save
install.py               installer for all systems and agents
tests/                   run on macOS, Linux and Windows
```

```bash
python3 -m unittest discover -s tests
```

On Windows the tests run the installed commands in PowerShell and in Git Bash.

## License

[MIT](LICENSE)
