# Development Plan

What to build in each step. Progress is recorded only in [TASKS.md](../../../TASKS.md).

- Backend first. Work on one step at a time; a step can start when the steps it needs are `done`.
- A step is `done` only when everything under **Build** and **Tests** is finished and `make check` passes.

## Details

| Phase | File |
|---|---|
| 1 Secure foundation | [phase-1.md](phase-1.md) |
| 2 Targets and discovery | [phase-2.md](phase-2.md) |
| 3 Vulnerability scanning | [phase-3.md](phase-3.md) |
| 4 Remediation | [phase-4.md](phase-4.md) |
| 5 Continuous management, 6 Advanced scanning | [phase-5-6.md](phase-5-6.md) |

Phases 5 and 6 are outlines. Detail them when phase 4 is finished, using what was learned.

## Infrastructure track

The installer, HTTPS, backups and separate containers come later and are described in [installation and operations](../../deployment/installation-and-operations.md). Until then, development uses a local PostgreSQL container, and the scanner worker runs as a local command. **The infrastructure track must be finished before the first public release with scanning**, because the scanner must be isolated from the website.

## When bugs are fixed

1. **With the module.** Fix a module's [known defects](../known-defects.md) before adding features to it. Sign-in and permission defects affect every module, so phase 1 fixes them first. Each fix gets a test.
2. **At the end of each phase.** Run the whole workflow once by hand and fix what it shows.
3. **When all code is written.** Review the complete product again before the first public release: permissions, security, speed and modules working together.

## Changing the plan

If a step turns out to be wrong or too large, change the plan in its own commit and explain why. Split a large step as 2.7a and 2.7b instead of renumbering.
