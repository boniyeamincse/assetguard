# AssetGuard: Instructions for AI Agents

Self-hosted vulnerability management: find assets, scan them, and get problems fixed by a team. Django 5.2, Python 3.12, server-rendered templates.

## Start here

1. From `backend/`, run `make next`. It prints the current step, its details and the last AI's handover note. Usually this is all you need to begin. (No `make`? Run `python3 scripts/next_step.py`.)
2. Follow the matching skill in `.agents/skills/<name>/SKILL.md`. If your tool does not load skills, read the file.
3. Open only the files the step names. **Do not study the whole project first**; it wastes tokens and the notes already cover it.

| Task | Skill |
|---|---|
| Continue development, or a step in the plan | `building-next-step` |
| Models, services, views, permissions, migrations | `building-backend-modules` |
| Detection rules, checks, tool adapters | `writing-scan-rules` |
| Dashboards, charts, severity colours | `building-charts` |

## Sources of truth

| Question | File |
|---|---|
| Where is development now? | `TASKS.md` |
| What did the last AI do? | `AI_LOG.md`, newest entry |
| How must it behave? | `docs/product/rules.md` |
| Who may do it? | `docs/security/scanner-security.md` |
| What does each module do and own? | `docs/modules/README.md`, then `docs/modules/<module>.md` |
| What is broken today? | `docs/development/known-defects.md` |
| What is stored? | `docs/architecture/database.md` |

Code that exists beats a document about the present; a document beats code about what is planned. If two documents disagree, stop and ask.

## Commands (from `backend/`)

```bash
make install   # dependencies, inside a virtual environment
make db-up     # start PostgreSQL; tests need it
make next      # current step, its details, last log entry
make progress  # update the summary in TASKS.md
make test      # all tests
make format    # fix style
make docs-check # links and module pages
make check     # everything CI runs
```

## Always

- Check permission on the server for every page, action and download.
- Change data only in services, and only through POST.
- Keep app labels without a prefix (`accounts`, not `apps.accounts`), and never edit a migration that has been released.
- Scan only containers started by the tests. Never scan a real host, even to try something.
- Never copy code, rules, text or design from Acunetix or another commercial product. Record every new dependency as `docs/legal/licensing-policy.md` requires.
- Never commit secrets, real scan results or real target names.
- Report what you ran and its real result. Say what you did not test.

## Before you stop

Whether finished or not:

1. Update the step's status in `TASKS.md` and run `make progress`.
2. Add an entry at the top of `AI_LOG.md`, following the rules there. If unfinished, say exactly where to continue.
3. Include both files in the commit of that work.

## Commits

Commit as soon as a piece of work is finished, without being asked, so the owner can follow progress.

- One commit for one related piece of work. Split unrelated changes.
- Run `make check` first. Commit only your own changes, and never commit failing work as finished.
- Work on a branch, not on `main`. Do not push; pushing needs the owner's approval.
- Message: `type(area): what changed (step 1.2)`, then a short explanation of why. Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`.
- Tell the owner the commit number and what it contains, in simple words.

## Ask the owner first

Changing a rule or permission, adding a dependency or service, deleting data or a column, and pushing, merging or releasing.
