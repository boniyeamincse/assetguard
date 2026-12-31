---
name: building-next-step
description: Use when asked to continue AssetGuard development, build the next feature or module, work on a numbered plan step such as 1.4 or 2.7, or update development progress.
---

# Building the Next Step

One step at a time, finished and recorded, so that any person or AI can continue from the repository alone.

## Steps

1. Run `make next` in `backend/` and `git status`. If there are changes you did not make, ask before touching them.
2. Read the printed step and log entry, then only the rules and documents they name. Read the current code: it may differ from the plan.
3. Set the step to `doing` in `TASKS.md` and run `make progress`.
4. Write the step's tests and see them fail for the expected reason.
5. Build the smallest change that passes. For code, use `building-backend-modules`, `writing-scan-rules` or `building-charts`.
6. Run `make format`, then `make check`.
7. Compare your work with every item under **Build**, **Tests** and **Done when**.
8. Update documents that are now wrong, including the **Progress** section of the module page, and `docs/CHANGELOG.md` if users will notice the change.
9. Set the step to `done` and run `make progress`. If something is missing, leave it `doing`. Either way, add an entry to `AI_LOG.md`.

10. Commit immediately, following **Commits** in `AGENTS.md`: `feat(accounts): prevent duplicate emails (step 1.2)`. Commit a large step in finished, working parts.

## When something does not fit

| Situation | Do |
|---|---|
| The plan conflicts with the code | Explain the difference and propose a plan change |
| The step is too large | Split it, such as 2.7a and 2.7b, before building |
| You need a decision only the owner can make | Set `blocked`, write the question under the step, and ask |
| You find an unrelated defect | Add it to the table in `docs/development/known-defects.md`; do not fix it in this step |
| A test fails and you do not know why | Find the cause. Do not weaken, skip or delete the test |

## Final report

Give, in this order: the step and its status, the commits, what changed for users, test results, what was not tested, and the next step.
