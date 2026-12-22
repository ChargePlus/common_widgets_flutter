---
name: codex
description: Optional Codex builder. Before implementation work in common_widgets_flutter (build, implement, fix, add, refactor, write tests, investigate), check whether this machine has Codex (`.claude/scripts/codex.sh available`). If it does, Claude leads and Codex builds: Claude briefs, Codex (headless, its own git-flow worktree, secrets sandbox) codes and runs dart format, flutter analyze and tests, Claude reviews and ships. If it does not, Claude does the work itself. Triggers: build, implement, fix, add, refactor, write tests, investigate, codex, delegate, offload.
---

# Optional: Claude leads, Codex builds

Codex is optional. Where it is installed, logged in and has trusted this
repo, bulk coding goes to it; everywhere else Claude works as usual, with
nothing to set up. `.claude/agents/codex.md` is the same flow as a pstack
subagent; this skill is the same flow when you drive `codex.sh` yourself.

## 0. Is Codex here? (once per session)

```
.claude/scripts/codex.sh available
```

- **Exit 0**: delegate. Claude's tokens go to judgement: scoping, the brief,
  review against `CLAUDE.md` and `.claude/extensions/review/gates.md`,
  committing, the PR. Codex's go to reading code, editing, and running
  `dart format`, `flutter analyze` and the tests. Do it yourself when that is
  faster than writing the brief.
- **Exit 3** (every mode): Codex can't take the work here (not installed,
  logged out, repo not trusted, branch has no sandbox config; the reason is
  on stderr). Work in Claude, and don't mention Codex unless asked.
- **Exit 4**: the Codex run itself failed; the report shows its error. A
  transient error (capacity, network) is worth one `resume`; otherwise do
  the work in Claude.
- **Exit 2**: bad arguments, or "Codex changed its own sandbox or guard
  files" (anything under `.codex/` or `.claude/hooks/`): a security stop.
  Show the user the listed files, don't commit them, and don't continue
  that branch until they've looked.

The branch protocol still applies: report the state and **ask the user for
the base branch before `start`**, which creates a branch and a worktree.

Runs are long: launch `start`/`resume`/`review` with `run_in_background`
and wait for the notification; don't poll. Only Codex's final report is
printed; the full log is in `<git-common-dir>/codex-runs/<name>/`.

## 1. Brief (Claude)

Write the brief to the scratchpad, as for a peer: **Goal**, **Where** (files
to start from, the widget whose pattern to copy), **Constraints** (public API
that must not change, `CLAUDE.md` conventions, what NOT to touch),
**Acceptance** (tests under `test/widgets/` that must pass). The script
prepends the hard rules and the gates from `.codex/delegate.conf`.

## 2. Build (Codex)

```
.claude/scripts/codex.sh start feature|bugfix <camelCaseName> <brief.md> --from <base>
```

Runs `git flow <type> start` from the freshly fetched base into
`cwf-wt-codex-<name>` beside the checkout. Codex codes and leaves its
changes uncommitted.

## 3. Review (Claude)

In the worktree read `git status --short` and `git diff`, **and every
untracked file in full** (`git diff` leaves them out): the code, not just
the report. Run `dart format --line-length 80 --set-exit-if-changed lib
test`, `flutter analyze lib test` and the touched tests yourself if the
report looks thin. `codex.sh review <name>` gives a read-only second
opinion. For problems, write feedback (file:line, what's wrong, what you
expect) and `codex.sh resume <name> <feedback.md>`: same thread. After three
rounds on one issue, fix it yourself or ask the user.

## 4. Land (Claude)

Commit in the worktree (Conventional Commits), then the `review-gates`
skill opens the PR. Codex never commits, pushes or merges.

## Read-only questions

`codex.sh ask <question.md> [--in <dir>]` runs a read-only sweep in place of
a long grep session; `codex.sh review-diff [--base <ref>] [--in <dir>]`
reviews a branch plus uncommitted work.

## Secrets protection

- **Hooks** (`.codex/hooks.json`): `.claude/hooks/guard_secrets.py`, the
  guard Claude runs too (`.claude/settings.json`), checks every Codex shell
  command, `apply_patch` and tool output for `.env*`, `*.pem`, `*.private`,
  signing keys and secret values. `.env.example`, `.template`, `.templete`
  and `.sample` stay readable. On an internal error the guard blocks.
- **Sandbox** (`.codex/config.toml`): read-only for ask/review, worktree
  writes and network for builds. Each run also denies, by absolute path,
  every key file `guard_secrets.py --key-dirs` finds in the checkout and the
  main one. This package has none; the denies cover a stray `.env`.
- Codex runs the guard copy pinned in the run log, so editing the worktree's
  guard changes nothing; a resume or review refuses a worktree whose sandbox
  or guard Codex changed.
- This repo is public: if a report shows anything secret-looking, stop and
  tell the user.

## Housekeeping

Never `resume`/`start` over another session's worktree. When a branch is
merged or abandoned: `git worktree remove` its `cwf-wt-codex-<name>` and
`rm -rf <git-common-dir>/codex-runs/<name>`.
