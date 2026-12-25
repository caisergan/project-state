# Set up project state

1. Run `python3 ~/.claude/skills/project-state/scripts/state.py init` in the project folder. It creates `.project-state/`,
   which ignores itself in git, and prints an outline of the repo.
2. From the outline, read only what explains the structure: the main manifest, the entry points, and the README if there
   is no CLAUDE.md or AGENTS.md. About ten files is enough. The map grows with real work, so an incomplete map is fine
   and a guessed one is not: leave out what you did not see.
3. Fill in `.project-state/STATE.md`, then save with a now note as described in SKILL.md.

At most 80 lines and 8,000 characters. Keep the English section titles, because the script looks them up:

- **What it is**: at most three lines, including the stack. This is loaded every time; the other sections are looked up.
- **Run / test / build**: exact commands, ports, required services.
- **Map**: one bullet per area, `path: what it does, key names`, under short area titles without `##`. Name functions and
  types, not line numbers, which go stale. Write full paths from the repo root.
- **Decisions**: the choice and its reason, so it is not reopened later.
- **Traps**: what looks right but fails, and what works. Name the files involved so a search for them finds the trap.

Leave out what CLAUDE.md or AGENTS.md already says and what git records. Never write passwords, tokens or keys; name the
place they are kept. Write in the language the project's notes use, or else the user's, but keep code names as they are.
