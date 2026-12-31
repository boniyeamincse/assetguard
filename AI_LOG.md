# AI Log

Short handover notes, newest first, so the next AI or person can continue without studying the whole project again.

**Rules:** add one entry when you finish or stop. At most 150 words. Write only what the code, Git history and other documents do not show. Keep the newest 10 entries here; move older ones to `docs/archive/ai-log.md`. Never write passwords, real targets or scan results.

```
## YYYY-MM-DD | step | AI name | finished or unfinished
- Done:
- Good to know:
- Not done or not tested:
- Next:
```

## 2026-12-31 | before step 1.1 | Claude Opus 5.6 | finished

- Done: project restructured, platform designed, 47 steps planned, defects recorded. No planned feature is built yet.
- Good to know: tests pass on Python 3.12. System Python 3.14 failed with Django 5.1; 5.2 worked. There is no virtual environment in the repository, so create one with `uv venv --python 3.12`.
- Good to know: app labels have no prefix, so old databases still work. Keep it that way.
- Good to know: the owner writes in Bangla and wants short, simple explanations.
- Not done or not tested: GitHub CI has never run, because nothing has been pushed. The skills have not been tried by another AI.
- Next: step 1.1.
