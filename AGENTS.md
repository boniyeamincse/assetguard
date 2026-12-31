# AssetGuard: Instructions for AI Agents

Self-hosted vulnerability management: find assets, scan them, and get problems fixed by a team. Django 5.2, Python 3.12, server-rendered templates.

## Start here

1. From `backend/`, run `make next` to see the current step.
2. Follow the matching skill in `.agents/skills/<name>/SKILL.md`. If your tool does not load skills, read the file.

| Task | Skill |
|---|---|
| Continue development, or a step in the plan | `building-next-step` |
| Models, services, views, permissions, migrations | `building-backend-modules` |
| Detection rules, checks, tool adapters | `writing-scan-rules` |
| Dashboards, charts, severity colours | `building-charts` |

## Sources of truth

| Question | File |
|---|---|
| What is next? | `docs/development/plan/README.md` |
| How must it behave? | `docs/product/rules.md` |
| Who may do it? | `docs/security/scanner-security.md` |
| What does each module do and own? | `docs/modules/README.md`, then `docs/modules/<module>.md` |
| What is broken today? | `docs/development/known-defects.md` |
| What is stored? | `docs/architecture/database.md` |

Code that exists beats a document about the present; a document beats code about what is planned. If two documents disagree, stop and ask.

## Commands (from `backend/`)

```bash
make install   # dependencies, inside a virtual environment
make next      # next step of the plan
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

## Commits

Commit as soon as a piece of work is finished, without being asked, so the owner can follow progress.

- One commit for one related piece of work. Split unrelated changes.
- Run `make check` first. Commit only your own changes, and never commit failing work as finished.
- Work on a branch, not on `main`. Do not push; pushing needs the owner's approval.
- Message: `type(area): what changed (step 1.2)`, then a short explanation of why. Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`.
- Tell the owner the commit number and what it contains, in simple words.

## Ask the owner first

Changing a rule or permission, adding a dependency or service, deleting data or a column, and pushing, merging or releasing.
