---
name: project-state
description: >-
  Short saved state per project (where work stopped, code map, decisions, traps) plus a one-call code finder, so work
  continues without re-reading the repo. Use at the start of work in a project with a .project-state/ folder, on "where
  were we", "continue", "nerede kalmıştık", "kaldığımız yerden devam", "projeyi tekrar tarama", "durumu kaydet", and to
  save after finishing work there. Not for user preferences: those go to memory.
argument-hint: "[init | save]"
allowed-tools:
  - Bash(python3 *project-state/scripts/state.py*)
  - Bash(python *project-state/scripts/state.py*)
  - Bash(py *project-state/scripts/state.py*)
  - PowerShell(python3 *project-state/scripts/state.py*)
  - PowerShell(python *project-state/scripts/state.py*)
  - PowerShell(py *project-state/scripts/state.py*)
---

# Project state

!`python3 ~/.claude/skills/project-state/scripts/state.py brief`

If you see a command above and not its output (Codex does not run it for you), run it now, from the project folder. For
another project add `--dir <folder>`. `state.py` below stands for that whole command up to `state.py`.

- User asked to set this up → read `references/init.md` in this skill's folder and follow it.
- No state and nobody asked for any → work the normal way, create nothing, and offer to set it up in one line
  (`/project-state init`, in Codex `$project-state init`).

## Work

Every file opened and every extra call is paid for again on each later turn, so get to the right lines in few steps.

1. **Status questions**: answer from the block above. It is complete; open nothing.
2. **Finding things**: run `state.py find <words>` before any other search. Give it all the words at once, in the
   language of the code (`find login rate limit`). It returns the matching notes, definitions as `path:start-end` and the
   best files. `find map`, `find traps`, `find decisions` or `find run` prints that whole section.
3. **Reading**: open only the ranges it returned, several in one turn. Read a whole file only if it is short or you will
   change most of it. No folder listings, README tours or explorer agents.
4. **Trust**: files marked `*` changed after the notes were written. When a note and the code disagree, the code is right:
   fix the note.

## Save

After work that changed the project, before your final reply. Not after plain questions.

```
python3 ~/.claude/skills/project-state/scripts/state.py save --log "Added CSV export to the orders page" --note "Doing: order export (CSV done, PDF not started)" --note "Next: PDF export in src/orders/export.ts, reuse buildRows()" --note "Open: include cancelled orders? The user has not decided." --note "Unverified: only tried with 20 orders"
```

- Each `--note` is one line of this branch's now note, and together they replace the old one: what someone without this
  session needs for the next step. At most 12 lines. Quote them the way your shell needs.
- `--log` is one line of history: the result, not the activity. Older lines are in `.project-state/LOG.md`.
- First edit `.project-state/STATE.md` if you learned something lasting (new or moved module, decision with its reason,
  trap) or a line became wrong. One fact per bullet, with full paths and names, because `find` returns single bullets.
- Linked worktrees share the main checkout's state: branch-only facts go in the now note. In a sandbox limited to the
  current folder, saving from a worktree needs the user's approval.
