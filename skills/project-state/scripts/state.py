#!/usr/bin/env python3
"""Compact per-project state for coding agents: brief / find / init / save. Stdlib only, Python 3.9+."""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

DIR = ".project-state"
# How agents call this script. install.py rewrites this exact text, here and in the .md files, to fit the machine.
COMMAND = 'python3 ~/.claude/skills/project-state/scripts/state.py'
STATE_MAX = (80, 8000)   # lines, characters
NOW_MAX = (12, 1200)
FULL_STATE = 1500        # a STATE.md up to this many characters is shown whole
SHOW_FILES = 12
SHOW_COMMITS = 5
SHOW_LOG = 3
SHOW_NOTES = 8
SHOW_DEFS = 10
SHOW_HITS = 8
WALK_MAX = 20000
SKIP_DIRS = {
    ".git", DIR, "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "out", "target",
    ".next", ".nuxt", ".cache", ".turbo", "DerivedData", "Pods", ".build", ".gradle", ".idea", "coverage",
}
MANIFESTS = (
    "package.json", "pyproject.toml", "requirements.txt", "Cargo.toml", "go.mod", "Package.swift", "Gemfile",
    "pom.xml", "build.gradle", "build.gradle.kts", "composer.json", "Makefile", "justfile",
    "docker-compose.yml", "Dockerfile", "project.yml",
)
TEMPLATE = """# {name}

## What it is


## Run / test / build


## Map


## Decisions


## Traps

"""


def git(cwd, *args):
    """Return stdout, or None when git fails or is missing."""
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    try:
        r = subprocess.run(["git", "-C", str(cwd), *args], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, timeout=15, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


class Project:
    def __init__(self, start):
        start = Path(start).resolve()
        top = git(start, "rev-parse", "--show-toplevel")
        self.is_git = bool(top)
        if self.is_git:
            self.tree = Path(top.strip())            # the checkout we are in
            common = Path((git(start, "rev-parse", "--path-format=absolute", "--git-common-dir") or "").strip())
            # Linked worktrees share the main checkout's state; submodules and bare repos keep their own.
            self.root = common.parent if common.name == ".git" else self.tree
            self.branch = (git(start, "symbolic-ref", "--short", "-q", "HEAD") or "detached").strip()
            self.head = (git(start, "rev-parse", "-q", "--verify", "HEAD") or "").strip()
        else:
            self.tree = self.root = self._find_up(start)
            self.branch, self.head = "main", ""
        self.dir = self.root / DIR
        self.state = self.dir / "STATE.md"
        self.log = self.dir / "LOG.md"
        slug = re.sub(r"[^A-Za-z0-9._-]+", "-", self.branch)
        self.now = self.dir / "now" / (slug + ".md")
        self.stamp = self.dir / "now" / (slug + ".json")

    @staticmethod
    def _find_up(start):
        home = Path.home()
        for p in (start, *start.parents):
            if p == home or p == p.parent:
                break
            if (p / DIR).is_dir():
                return p
        return start

    def sig(self, rel):
        try:
            st = os.lstat(self.tree / rel)
        except OSError:
            return None
        return [st.st_mtime_ns, st.st_size]

    def differs_from(self, commit):
        """{path: word} for tracked and untracked files that differ from commit."""
        out = {}
        raw = git(self.tree, "diff", "--name-status", "-z", "--no-renames", commit) or ""
        parts = raw.split("\0")
        words = {"A": "added", "D": "deleted"}
        for status, path in zip(parts[::2], parts[1::2]):
            out[path] = words.get(status[:1], "modified")
        for path in (git(self.tree, "ls-files", "-z", "-o", "--exclude-standard") or "").split("\0"):
            if path:
                out[path] = "untracked"
        return {p: w for p, w in out.items() if not p.startswith(DIR + "/")}


def load(path):
    try:
        data = json.loads(path.read_text("utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def clip(text, limit, name):
    lines, chars = limit
    text = text.strip()
    cut = "\n".join(text.splitlines()[:lines])[:chars]
    return cut if cut == text else cut + "\n[cut: {} is over its budget, shorten it]".format(name)


def base_stamp(p):
    """This branch's stamp, or the newest one from a branch HEAD was built on."""
    own = load(p.stamp)
    if own:
        return own, True
    if not p.is_git:
        return None, False
    others = [s for s in map(load, (p.dir / "now").glob("*.json")) if s and s.get("commit")]
    for s in sorted(others, key=lambda s: s.get("time", 0), reverse=True)[:20]:
        if git(p.tree, "merge-base", "--is-ancestor", s["commit"], "HEAD") is not None:
            return s, False
    return None, False


def walk_newer(p, since):
    found, seen = {}, 0
    for folder, dirs, files in os.walk(p.tree):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            seen += 1
            if seen > WALK_MAX:
                return found, False
            full = os.path.join(folder, f)
            try:
                if f != ".DS_Store" and os.lstat(full).st_mtime > since:
                    found[os.path.relpath(full, p.tree).replace(os.sep, "/")] = "modified"
            except OSError:
                pass
    return found, True


def changes(p, state_text):
    stamp, own = base_stamp(p)
    if not stamp:
        return ["No save point yet for this branch, so changes are unknown."]
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(stamp.get("time", 0)))
    lines = []
    if p.is_git:
        commit = stamp.get("commit") or ""
        if not commit:
            return ["Saved {}, before the first commit, so changes are unknown.".format(when)]
        if git(p.tree, "cat-file", "-e", commit + "^{commit}") is None:
            return ["Saved {}, but that commit no longer exists. Check `git log` before trusting the map.".format(when)]
        files = p.differs_from(commit)
        if own and stamp.get("tree") == str(p.tree):
            dirty = stamp.get("dirty", {})
            for path, old in dirty.items():
                if path not in files:
                    files[path] = "reverted or removed"
                elif p.sig(path) == old:
                    del files[path]              # already in this shape when the state was saved
        lines.append("Saved {} at {}{}.".format(when, commit[:9], "" if own else " (on branch {})".format(stamp.get("branch"))))
        count = (git(p.tree, "rev-list", "--count", commit + "..HEAD") or "0").strip()
        if count != "0":
            lines.append("{} new commit(s):".format(count))
            log = git(p.tree, "log", "--format=%h %s", "-n", str(SHOW_COMMITS), commit + "..HEAD") or ""
            lines += ["  " + l[:140] for l in log.splitlines()]
    else:
        files, complete = walk_newer(p, stamp.get("time", 0))
        lines.append("Saved {} (no git: found by file time, deletions are not seen).".format(when))
        if not complete:
            lines.append("Stopped after {} files; the list may be incomplete.".format(WALK_MAX))
    if not files:
        lines.append("No files changed since.")
        return lines
    lines.append("{} file(s) changed since (* = named in STATE.md, its line may be stale):".format(len(files)))
    # Files the map talks about come first: they are the ones that can make it wrong.
    order = sorted(files, key=lambda f: (f not in state_text, f))
    lines += ["{} {} ({})".format("*" if f in state_text else " ", f, files[f]) for f in order[:SHOW_FILES]]
    rest = order[SHOW_FILES:]
    if rest:
        dirs = Counter(os.path.dirname(f) or "." for f in rest)
        lines.append("  +{} more, mostly in: {}".format(
            len(rest), ", ".join("{} ({})".format(d, n) for d, n in dirs.most_common(8))))
    return lines


def other_branches(p):
    if not p.is_git:
        return []
    live = set((git(p.tree, "for-each-ref", "--format=%(refname:short)", "refs/heads") or "").splitlines())
    stamps = [s for s in map(load, (p.dir / "now").glob("*.json")) if s]
    stamps = [s for s in stamps if s.get("branch") in live and s.get("branch") != p.branch]
    stamps.sort(key=lambda s: s.get("time", 0), reverse=True)
    return ["{} ({})".format(s["branch"], time.strftime("%Y-%m-%d", time.localtime(s.get("time", 0)))) for s in stamps[:6]]


def sections(text):
    """[(title, [line, ...])] for the ## sections of STATE.md."""
    out = []
    for line in text.splitlines():
        if line.startswith("## "):
            out.append((line[3:].strip(), []))
        elif out and line.strip():
            out[-1][1].append(line.rstrip())
    return out


def core(text):
    """What to load every time: the whole file when it is small, else the summary and an index of the rest."""
    if len(text) <= FULL_STATE:
        return re.sub(r"\n{2,}", "\n", text.strip())
    out, index = [text.splitlines()[0]], []
    for title, lines in sections(text):
        if title.lower().startswith("what"):
            out.append(clip("\n".join(lines), (4, 500), "What it is"))
        elif lines:
            areas = [l.strip().rstrip(":") for l in lines if not l.startswith((" ", "\t", "-", "*"))]
            index.append("{} ({}{})".format(title, len(lines), ": " + ", ".join(areas) if areas and len(areas) < 12 else ""))
    out.append("On file, load with `find`: " + "; ".join(index))
    return "\n".join(out)


def brief(p, hook):
    if not p.state.is_file():
        if not hook:
            print("No project state for {} yet.".format(p.root))
        return
    text = p.state.read_text("utf-8")
    out = ['<project-state root="{}" branch="{}">'.format(p.root, p.branch), core(text)]
    if p.now.is_file():
        out += ["## Now", clip(p.now.read_text("utf-8"), NOW_MAX, "the now note")]
    if p.log.is_file():
        out += ["## Recent work"] + [l[:180] for l in p.log.read_text("utf-8").splitlines() if l.strip()][-SHOW_LOG:]
    out += ["## Since the last save"] + changes(p, text)
    others = other_branches(p)
    if others:
        out.append("Other branches with saved work: " + ", ".join(others))
    out.append("</project-state>")
    if hook:
        out.append("Status questions: answer from this alone. To locate anything, run `{} find <words>` first (notes + "
                   "code as path:start-end) and read only those ranges. Do not tour the repo. Code wins over notes. After "
                   "changing the project, save with the project-state skill.".format(COMMAND))
    print("\n".join(out))


# --- find -------------------------------------------------------------------------------------------------------------

MODIFIERS = (r"(?:(?:export|default|public|private|protected|internal|fileprivate|static|async|abstract|final|override|"
             r"open|readonly|declare|pub(?:\([^)]*\))?|mutating|@\w+)\s+)*")
DEF = re.compile(r"^(\s*)" + MODIFIERS + r"(?:function\*?|class|interface|type|enum|struct|trait|protocol|extension|actor|"
                 r"def|fn|func|fun|object|module|namespace|create\s+table(?:\s+if\s+not\s+exists)?)\s+([\w$.\"]+)", re.I)
TOP = re.compile(r"^()" + MODIFIERS + r"(?:const|let|var|val)\s+([\w$]+)")
METHOD = re.compile(r"^(\s+)" + MODIFIERS + r"([A-Za-z_$#][\w$]*)\s*(?:<[^>]*>)?\([^;]*[{(,]\s*$")
NOT_NAMES = {"if", "for", "while", "switch", "catch", "return", "await", "new", "else", "super", "function", "with", "when", "expect",
             "describe", "it", "test"}
NOISE = ["*.lock", "*-lock.json", "*-lock.yaml", "*.min.*", "*.map", "*.svg", "*.snap", "*.csv", "*.tsv", "*.jsonl", "*.ndjson",
         "*.log", "*.sql.gz", "*.xcstrings", "*.pbxproj"]
TESTS = re.compile(r"(^|/)(tests?|__tests__|spec|fixtures|e2e)(/|$)|[._-](test|spec)\.", re.I)
DOCS = re.compile(r"\.(md|mdx|txt|rst|json|ya?ml|html|css)$", re.I)


def find_notes(text, words):
    found = []
    for title, lines in sections(text):
        if any(w in title.lower().split() for w in words):
            return ["[{}]".format(title)] + lines          # asked for a whole section by name
        area, items = "", []
        for line in lines:
            if line.startswith(("- ", "* ")):
                items.append([area, line])
            elif line.startswith((" ", "\t")) and items:
                items[-1][1] += " " + line.strip()
            else:
                area = line.strip()
        for area, item in items:
            own = sum(w in item.lower() for w in words)
            score = own * 2 + sum(w in area.lower() for w in words)
            if score:
                found.append((-score, len(found), item))
    return [item for _, _, item in sorted(found)[:SHOW_NOTES]]


def matcher(word):
    """Match at the start of a word part: "rate" hits loginRate, RATE_LIMIT and rates, not migrate."""
    return re.compile(r"(?<![A-Za-z])(?i:{0})|(?<=[a-z0-9]){1}".format(re.escape(word), re.escape(word[:1].upper() + word[1:])))


def grep(p, words):
    """{path: [(line number, text)]}, or None when the search itself failed."""
    args = ["grep", "-nIiF", "-z", "--full-name", "-m", "200"]
    args += ["--untracked"] if p.is_git else ["--no-index", "--exclude-standard"]
    for w in words:
        args += ["-e", w]
    skip = [":(exclude,glob)**/{}/**".format(d) for d in sorted(SKIP_DIRS)] + [":(exclude,glob)**/" + n for n in NOISE]
    try:
        # LC_ALL=C: ignoring case byte by byte is many times faster than in UTF-8.
        r = subprocess.run(["git", "-C", str(p.tree), *args, "--", ".", *skip], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, timeout=20, env=dict(os.environ, LC_ALL="C"))
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode > 1 and not r.stdout:
        return None
    hits = {}
    for row in r.stdout.decode("utf-8", "replace").split("\n"):
        m = re.match(r"([^\0]+)\0(\d+)[\0:](.*)", row, re.S)
        if m:
            hits.setdefault(m.group(1), []).append((int(m.group(2)), m.group(3)))
    return hits


def named_files(p):
    if p.is_git:
        return [f for f in (git(p.tree, "ls-files", "-z", "-co", "--exclude-standard") or "").split("\0")
                if f and not f.startswith(DIR + "/") and not any(fnmatch.fnmatch(f, n) for n in NOISE)
                and not SKIP_DIRS.intersection(f.split("/")[:-1])]
    return list(walk_newer(p, 0)[0])


def block_end(lines, start, indent):
    """Last line of the block that starts on line `start` (1-based), judged by indentation."""
    for i in range(start, min(len(lines), start + 400)):
        line = lines[i]
        if not line.strip() or len(line) - len(line.lstrip()) > indent:
            continue
        closes = line.lstrip()[0] in ")}]" or line.strip() == "end"
        if closes and line.rstrip().endswith(("{", ":", "(")):
            continue                                       # the signature ended here, the body follows
        return i + 1 if closes else max(start, i)
    return min(len(lines), start + 400)


def squeeze(numbers):
    runs = []
    for n in numbers:
        if runs and n - runs[-1][1] <= 3:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ", ".join(str(a) if a == b else "{}-{}".format(a, b) for a, b in runs[:8]) + (", ..." if len(runs) > 8 else "")


def find(p, words):
    words = list(dict.fromkeys(w.lower() for w in words if len(w) > 1))
    if not words:
        sys.exit("find needs one or more words, for example: find login rate limit")
    notes = find_notes(p.state.read_text("utf-8"), words) if p.state.is_file() else []
    if notes:
        print("\n".join(notes))
        if notes[0].startswith("["):
            return
    hits = grep(p, words)
    if hits is None:
        print("The code search failed (is git installed?). Use your own search.")
        return
    tests = [matcher(w) for w in words]
    count = lambda text: sum(bool(t.search(text)) for t in tests)
    for path in named_files(p):                            # a file can be the answer without containing the word
        if path not in hits and count(path):
            hits[path] = []
    files, defs = [], []
    for path, rows in hits.items():
        rows = [(n, t, count(t)) for n, t in rows if len(t) < 1000]     # longer lines are data or minified code
        rows = [r for r in rows if r[2]]
        in_path = count(path)
        if not rows and not in_path:
            continue
        everywhere = count(path + "\n" + "\n".join(r[1] for r in rows))
        score = 10 * max([r[2] for r in rows] or [0]) + 8 * in_path + 5 * everywhere + min(len(rows), 10)
        score -= 15 if TESTS.search(path) else 12 if DOCS.search(path) or "/" not in path and path.startswith(".") else 0
        files.append((-score, path, rows))
        for n, text, _ in rows:
            m = DEF.match(text) or TOP.match(text) or METHOD.match(text)
            if m and m.group(2) not in NOT_NAMES and not re.match(r"\s*type\s+\w+,?\s*$", text):
                named = count(m.group(2))
                if named:
                    defs.append((-(20 * named + score), path, n, len(m.group(1)), text.strip()))
    files.sort()
    defs.sort()
    if defs:
        print("Definitions:")
    cache = {}
    for _, path, n, indent, text in defs[:SHOW_DEFS]:
        if path not in cache:
            try:
                cache[path] = (p.tree / path).read_text("utf-8", "replace").splitlines()
            except OSError:
                cache[path] = []
        print("{}:{}-{} {}".format(path, n, max(n, block_end(cache[path], n, indent)), text[:90]))
    if files:
        print("Files, best match first (lines):")
    for _, path, rows in files[:SHOW_HITS]:
        # Lines with the most of the words come first when there are too many to list.
        top = sorted(sorted(rows, key=lambda r: -r[2])[:24])
        print("{}: {}".format(path, squeeze([r[0] for r in top]) or "matches by name"))
    more = len(files) - SHOW_HITS
    if more > 0:
        print("+{} more files. Add a word to narrow it down.".format(more))
    if not files:
        print("No code matches. Try other words, in the language the code uses.")


# --- init and save ----------------------------------------------------------------------------------------------------

def init(p):
    if p.root in (Path.home(), Path(p.root.anchor)):
        sys.exit("Refusing to create state in {}. Pass the project folder with --dir.".format(p.root))
    (p.dir / "now").mkdir(parents=True, exist_ok=True)
    if p.state.exists():
        print("Kept the existing {}".format(p.state))
    else:
        p.state.write_text(TEMPLATE.format(name=p.root.name), "utf-8")
        print("Created {}".format(p.state))
    # The folder ignores itself, so neither tracked files nor .git change (sandboxes often forbid writing to .git).
    (p.dir / ".gitignore").write_text("*\n", "utf-8")
    outline(p)


def outline(p):
    if p.is_git:
        files = [f for f in (git(p.tree, "ls-files", "-z", "-co", "--exclude-standard") or "").split("\0") if f]
    else:
        files = list(walk_newer(p, 0)[0])
    files = [f for f in files if not f.startswith(DIR + "/")]
    dirs = Counter("/".join(f.split("/")[:-1][:2]) or "." for f in files)
    exts = Counter(os.path.splitext(f)[1] or "(none)" for f in files)
    print("\nOutline: {} files".format(len(files)))
    print("Types: " + ", ".join("{} {}".format(e, n) for e, n in exts.most_common(8)))
    print("Folders (2 levels):")
    for d, n in dirs.most_common(30):
        print("  {} ({})".format(d, n))
    found = [f for f in files if f.count("/") <= 2 and os.path.basename(f) in MANIFESTS]
    docs = [f for f in files if f.count("/") <= 1 and f.lower().endswith((".md", ".mdx"))]
    print("Manifests: " + (", ".join(found[:15]) or "none"))
    print("Docs: " + (", ".join("{} ({} KB)".format(f, (p.sig(f) or [0, 0])[1] // 1024) for f in docs[:20]) or "none"))
    if p.head:
        print("Recent commits:")
        print(git(p.tree, "log", "--format=  %h %ad %s", "--date=short", "-n", "10") or "")


def save(p, message, notes):
    if not p.state.is_file():
        sys.exit("No state here yet. Run init first.")
    now = "\n".join(sys.stdin.read() if n == "-" else n for n in notes or []).strip()
    p.now.parent.mkdir(parents=True, exist_ok=True)
    if now:
        p.now.write_text(now + "\n", "utf-8")
    stamp = {"branch": p.branch, "commit": p.head, "time": time.time(), "tree": str(p.tree), "dirty": {}}
    if p.head:
        stamp["dirty"] = {f: p.sig(f) for f in list(p.differs_from("HEAD"))[:2000]}
    tmp = p.stamp.with_suffix(".tmp")
    tmp.write_text(json.dumps(stamp), "utf-8")
    os.replace(tmp, p.stamp)
    line = " ".join(message.split())
    with open(p.log, "a", encoding="utf-8") as f:
        f.write("- {} [{}{}] {}\n".format(time.strftime("%Y-%m-%d %H:%M"), p.branch, " " + p.head[:9] if p.head else "", line))
    print("Saved: {} ({}{})".format(p.dir, p.branch, " at " + p.head[:9] if p.head else ""))
    for path, limit in ((p.state, STATE_MAX), (p.now, NOW_MAX)):
        if path.is_file():
            text = path.read_text("utf-8").strip()
            if len(text.splitlines()) > limit[0] or len(text) > limit[1]:
                print("Over budget: {} has {} lines / {} characters (max {} / {}). Shorten it now.".format(
                    path, len(text.splitlines()), len(text), *limit))
    if not now and not p.now.is_file():
        print("There is no now note for this branch yet: add one with --note.")


def main():
    for stream in (sys.stdin, sys.stdout, sys.stderr):     # Windows would use a legacy code page for pipes
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=["brief", "find", "init", "save"])
    ap.add_argument("words", nargs="*", help="find: words to look for in the notes and the code")
    ap.add_argument("--dir", default=".", help="any folder inside the project")
    ap.add_argument("--hook", action="store_true", help="brief: stay silent when there is no state, never fail")
    ap.add_argument("--log", help="save: one line on what was done")
    ap.add_argument("--note", action="append", metavar="LINE",
                    help="save: one line of the now note, repeatable; replaces the old note; - reads it from stdin")
    a = ap.parse_args()
    if a.command == "save" and not (a.log or "").strip():
        ap.error('save needs --log "what was done"')
    if a.hook:
        try:
            brief(Project(a.dir), True)
        except Exception as e:  # a broken note must not get in the way of starting a session
            print("project-state could not be read: {}".format(e), file=sys.stderr)
        return
    p = Project(a.dir)
    {"brief": lambda: brief(p, False), "find": lambda: find(p, a.words), "init": lambda: init(p),
     "save": lambda: save(p, a.log, a.note)}[a.command]()


if __name__ == "__main__":
    main()
