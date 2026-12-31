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

## 2027-01-01 | step 2.9 | Claude Opus 5.6 | finished

- Done: heartbeat, cancel and scan times checked during every tool run, checkpoints, `services/recovery.py`, removal of folders left by killed workers.
- Good to know: call `work.pulse()` in every loop of a new stage and pass `tick=work.pulse` to `ToolRun`. Anything a later stage needs must be in `Work.save()` and `restore()`, or it is lost after a crash.
- Good to know: tests set `PULSE` to 0; use 3 for large networks, or the test asks the database for each address.
- Good to know: if tests stop with "cannot pickle traceback", run them without `--parallel`.
- Checked in Docker: worker killed during a port scan, and cancel with the real Naabu (3 seconds).
- Not tested: power loss of the whole machine, a long scan over several nights.
- Next: step 2.10, the pages.

## 2027-01-01 | step 2.8 | Claude Opus 5.6 | finished

- Done: dnsx, tlsx and httpx adapters, subdomains, `scanner/stages/services.py`, service details on the asset page. A Discovery scan can now end as completed.
- Owner's decision: private product, so do not review licenses of open-source tools. Commercial code stays forbidden.
- Good to know: the tools get IP addresses, never names to look up. Always pass `resolvers` to dnsx.
- Good to know: the GitHub repository was public on this day; the owner wants it private. Ask before pushing.
- Not done: services without TLS or HTTP, such as SSH, have no product or version.
- Not tested: real internet sites, IPv6 with the real tools, arm64.
- Next: step 2.9.

## 2027-01-01 | step 2.7 | Claude Opus 5.6 | finished

- Done: Naabu adapter, `scanner/stages/`, the Discovery profile, tools as their own user in Docker.
- Also fixed: the database in the image needed no password.
- Good to know: stages receive `Work`. `reserve_addresses()` sends a scan back to the queue if another one is busy with the same address.
- Good to know: do not use Naabu's `-top-ports`; it is Nmap data.
- Good to know: tests cannot find real tools; an older test had scanned `192.0.2.1`. Only `ContainerTests` names the program; CI skips it.
- Not done: the licenses of the Go libraries in Naabu; needed before publishing an image. A killed worker leaves a folder in `/tmp` (2.9).
- Not tested: IPv6 with the real tool, a large network, arm64.
- Next: step 2.8. It downloads httpx, tlsx and dnsx; ask the owner first.

## 2027-01-01 | step 2.6 | Claude Opus 5.6 | finished

- Done: `Address`, `Service`, `record_observation()`, `merge_assets()`, `retire_asset()`; the migration copies typed addresses.
- Differs from the plan: no `Asset.identifier`. `Address.identifies` replaces it, so a scan after a merge finds the kept asset.
- Good to know: use one transaction for each host in `record_observation()`. Holding several assets can make two scans wait for each other.
- Good to know: `apps.assets` triggers `apps.vulnerabilities` through the signal `assets_merged`.
- Good to know: the general part of `apps/targets/addresses.py` moved to `core/utilities/addresses.py`.
- Done after the step, at the owner's request: the merge page, which was planned for 2.10.
- Not done: nothing marks a service closed yet; the save stage of 2.7 must do it for ports it checked.
- Next: step 2.7. It downloads Naabu; ask the owner first.

## 2027-01-01 | step 2.5 | Claude Opus 5.6 | finished

- Done: `ToolRun`, the adapter interface, pinned versions and `make tools`. Checksums match the releases.
- Good to know: the tests use `fake_tool.py`. Removing a protection from the runner makes them fail; keep it that way.
- Good to know: no `preexec_fn`, because the worker has threads. Limits are set right after the start.
- Not done: tools still run as the worker's own user and could read its environment through `/proc`. Step 2.7 must fix this before the image contains a tool.
- Not tested: the real tools. None was downloaded; ask the owner before running `make tools`. The installer was tested with a local file.
- Next: step 2.6.

## 2027-01-01 | step 2.4 | Claude Opus 5.6 | finished

- Done: `apps/scans` with request, cancel and states; `scanner/orchestrator`; one worker for each queue.
- Differs from the plan: at its start a scan's scope may become narrower, because exclusions always win. Only a container protects its whole network; otherwise nobody could scan their own office.
- Good to know: lock the target, then the scans. A joined `select_for_update` without `of` caused a deadlock.
- Good to know: `STAGES` in `scanner/orchestrator/run.py` is empty, so every scan ends as failed. There is no built-in profile; step 2.7 adds Discovery.
- Not done: a scan whose worker dies stays running and blocks its hosts until step 2.9.
- Next: step 2.5. It downloads pinned tools; ask the owner first.

## 2027-01-01 | after step 2.3 | Claude Opus 5.6 | finished

- Done: the owner chose this addition. Super Admins get a notification when a job fails for good.
- Good to know: `core.jobs.job_failed` is a signal, so `core` does not import `notifications`. The message leaves out the error. A second message comes only after the first is read.
- Good to know: only staff superusers can open Django admin, so only they get a link.
- Not done or not tested: a killed worker or a job of an unknown name sends no message. Nothing warns when no worker is running; the owner was offered that.
- Next: step 2.4.

## 2026-12-31 | step 2.3 | Claude Opus 5.6 | finished

- Done: Procrastinate 3.12.0 behind `core/jobs.py`; `make worker`; auto-close, reminders and daily totals run on a schedule.
- Also fixed: a reminder could be sent twice and showed UTC time; accepted risks expired on the server's date instead of the organization's.
- Good to know: a module lists its jobs in `tasks.py`. Queue one with `jobs.start()` inside the transaction that saves the record.
- Good to know: `scripts/run_daily_jobs.sh` was removed; the three commands remain.
- Tested in Docker: the 23:55 totals were saved, a killed worker restarted, and the container stopped in 4 seconds.
- Not done or not tested: updating an existing Docker volume. A job whose worker is killed stays "doing"; scan jobs need the planned recovery.
- Next: step 2.4. Give each queue its own worker there.

## 2026-12-31 | step 2.2 | Claude Opus 5.6 | finished

- Done: `scanner.scope.check()` and `apps.targets.selectors.scope_snapshot()`.
- Good to know: `Decision.addresses` holds the checked addresses. Connect to them, not to the name, or the answer may change between check and use.
- Good to know: `OWN_NETWORKS` is empty until an administrator fills it. Step 2.4 must add the worker's own networks to `own`; the plan says so.
- Good to know: the owner agreed to develop locally, run a module's tests while working and all tests before a commit, and rebuild the Docker image after each phase.
- Done after it: the Docker image was rebuilt and tried for phase 1. It needed two fixes: the notices file was ignored, and `docker exec` commands had no `SECRET_KEY`.
- Not done or not tested: no real DNS or tool was used.
- Next: step 2.3.

## 2026-12-31 | step 2.1 | Claude Opus 5.6 | finished

- Done: `apps/targets` with approval, exclusions, CSV import and pages.
- Good to know: `targets.view` was added to the two planned permissions, because rules.md says any permission in an area includes viewing it.
- Good to know: `apps/targets/addresses.py` has `network()` and `normalise()`; use them in step 2.2. `Target.objects.approved()` is the check for SCN-1.
- Good to know: Python's IDNA codec is the 2003 version, so names with letters such as "ß" must be typed in `xn--` form.
- Not done or not tested: withdrawing cannot cancel scans until step 2.4. Super Admins get no message about waiting targets.
- Next: step 2.2, the scope module.
