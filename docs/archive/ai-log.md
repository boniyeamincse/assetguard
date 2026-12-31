# Archived AI log

## 2026-12-31 | step 1.10 | Codex and Claude Opus 5.6 | finished

- Done: Codex built the offline interface, overview and snapshot. Claude reviewed it, then added page titles, clearer comparison text, the notices in the Docker image, and the documents.
- Good to know: inline scripts, `style=""` and `on...=` are blocked and a test refuses them. Put code in `static/`. Django's own debug error pages lose their styling for the same reason.
- Good to know: `line.html`, `meter.html` and `progress.html` are ready but unused until steps 2.10 and 5.1.
- Good to know: only one AI should work in this folder at a time. Two did today.
- Not done or not tested: the Docker image was not rebuilt; only Chromium was used.
- Next: step 2.1. Until step 2.3, someone must schedule `take_daily_snapshot`.

## 2026-12-31 | step 1.9 | Codex | finished

- Done: migrated isolated PostgreSQL to vulnerabilities.0007 and passed 242 tests. Checked the form at 390 and 1366 pixels in Chromium and saved a support email and a high severity deadline.
- Good to know: settings middleware adds one query on authenticated requests. With external stylesheets blocked the shared profile menu covers content. See defect 20 when testing step 1.10. The deadline tests include a daylight saving transition.
- Not tested: production data or other browsers.
- Next: step 1.10, offline interface and first overview.

## 2026-12-31 | step 1.8 | Codex | finished

- Done: reproduced all five defects on isolated PostgreSQL. Team reports dropped from 18 and 108 queries to 8 for both sizes. Twenty concurrent creations produced distinct codes in each app. Checked text and pagination in both PDF exports.
- Good to know: list tests raise page size to 100 so the second measurement renders all rows. Apply core.0001 before creating records on an existing installation.
- Not tested: production data, browser rendering or opening CSV files in spreadsheet software.
- Next: step 1.9, working settings and SLA days.

## 2026-12-31 | step 1.7 | Codex | finished

- Done: verified all eight file formats, size boundaries and download roles. Migrated a sample file from 0005 to 0006 on isolated PostgreSQL. Chromium confirmed that the original link through the app still works and that removed evidence returns 404.
- Good to know: use the download view. Evidence storage deliberately has no public URL. Existing uploads keep their paths. File validation checks format only. Step 1.9 can replace the constant in evidence_files.py with a typed setting.
- Not tested: production data, reverse proxy configuration or other browsers.
- Next: step 1.8, known defects and query limits.

## 2026-12-31 | step 1.6 | Codex | finished

- Done: the owner confirmed that only Super Admins may read the activity log. Existing custom grants are ignored. Tested audit rollback, proxy flags, retention, direct changes and account deletion on isolated PostgreSQL.
- Good to know: auditing evidence access required the download route from step 1.7. The development media route now serves only profile pictures. Keep the download service and test its logging when adding soft deletion.
- Not tested: live database, proxy deployment or browser. No retention schedule was installed.
- Next: step 1.7. Finish evidence validation, randomized storage names and soft deletion.

## 2026-12-31 | step 1.5 | Codex | finished

- Done: checked the status matrix, conflicting updates, notification POST actions and migration from 0003 on isolated PostgreSQL.
- Good to know: the existing notification forms already had CSRF tokens. The auto-close command now also reopens dated risks. No schedule was installed. Existing undated acceptances need owner review.
- Not tested: live database or browser. Open counts and filters stay in step 1.8.
- Next: step 1.6. Record workflow changes in the same transaction as their status history.

## 2026-12-31 | step 1.2a, user list | Codex | finished

- Done: made the user list responsive and kept the existing account permissions and filters.
- Good to know: the layout responds to the space left beside the sidebar. Use a separate test database with sample users to preview it.
- Not tested: real accounts or browsers other than Chromium.
- Next: step 1.5.

## 2026-12-31 | step 1.4 | Codex | finished

- Done: reviewed the inherited changes with owner approval and extended the role tests to public, personal and root routes.
- Good to know: the URL test enables email so it can exercise the forgot-password page. Without email that page intentionally returns 404.
- Not tested: browser layout and direct evidence links. Evidence file access in development remains open until step 1.7.
- Next: step 1.5. Start with POST-only notification actions and update their forms and tests together.

## 2026-12-31 | step 1.4 | Claude Opus 5.6 | unfinished: waiting for the owner, not committed

- Done: every page, count, report and download uses the policy; most vulnerability actions are POST-only; defects 1 and 9 fixed.
- Good to know: `tests/test_permissions.py` lists what each role reaches. A new URL without a permission fails there. Change its tables together with the permission table in the documents.
- Good to know: asset counts need `visible_assets(user)`. They fail on an asset loaded another way, on purpose, so they cannot count hidden vulnerabilities.
- Not done or not tested: evidence files themselves are still open by direct address in development (step 1.7). Pages were checked by screenshot at desktop width only.
- Next: step 1.5. Its POST part is left only for notifications.

## 2026-12-31 | step 1.3, team pages | Claude Opus 5.6 | finished

- Done: Create Team in the menu; the team list keeps its filters between pages; team pages fit a phone.
- Good to know: Team type has no default, so a script or test that creates a team must choose one.
- Not done or not tested: a leader cannot be chosen while creating a team, only afterwards on the team page.

## 2026-12-31 | steps 1.3 and 1.6, owner's five additions | Claude Opus 5.6 | finished

- Done: activity log for accounts and teams, teams while creating a user, end dates, unused accounts, invitations and forgotten passwords by email.
- Good to know: step 1.6 stays `todo` in TASKS.md because 1.4 comes first. Assets, vulnerabilities, settings and retention still need `record()`.
- Good to know: the audit table refuses UPDATE and DELETE. A retention job needs a migration that changes the trigger.
- Good to know: `EMAIL_ENABLED` hides everything about email until a server is set. `patch` on a base test class does not reach its subclasses.
- Not done or not tested: a real mail server; the Docker image was not rebuilt.

## 2026-12-31 | step 1.3, more user management | Claude Opus 5.6 | finished

- Done: User Management menu, totals, filters, CSV export, bulk actions, sign out everywhere, clearer delete page.
- Good to know: the owner wants work to stay inside the module they name. Ask before changing another one.
- Good to know: pages about a user need `context_object_name = 'user_obj'`. Django's default, `user`, replaces the signed-in user in the header.
- Good to know: a test run that was stopped leaves its database behind. Run `manage.py test --noinput`.
- Good to know: a page cannot replace a block of an included template, so `page_title` is in `base.html`.
- Not done or not tested: importing users from a file.

## 2026-12-31 | step 1.3 | Claude Opus 5.6 | finished

- Done: editable roles, permission catalog and policy, a role for each team member, pages for all of it.
- Good to know: the owner asked for custom roles and for teams made by users, so `is_leader` in the old plan became a team role.
- Good to know: a user object reads its team roles once. In tests, load the user again after changing a membership.
- Good to know: `TransactionTestCase` empties the roles table. Set `serialized_rollback = True`.
- Not done or not tested: assets, vulnerabilities and reports do not check permissions until step 1.4.
- Next: step 1.4.

## 2026-12-31 | step 1.2a | Claude Opus 5.6 | finished

- Done: password reset by a Super Admin, forced change of temporary passwords, POST-only account actions.
- Good to know: `PasswordChangeRequiredMiddleware` closes every page except change password and sign out. Add a page to its list only if it must work before the change.
- Good to know: there is no "forgot password" by email, because the product sends no email yet.
- Not done or not tested: role permissions are step 1.4; sign-ins in the audit log are step 1.6.
- Next: step 1.3.

## 2026-12-31 | sign-in page, before step 1.3 | Claude Opus 5.6 | finished

- Done: original logo (`static/images/logo.svg`), new sign-in page, start page redirect, demo data fix.
- Good to know: the sign-in page must load nothing from the internet; a test checks it. Other pages still use CDNs until phase 1 bundles them.
- Good to know: `make run` with `seed_data` gives demo accounts for looking at pages.
- Good to know: the owner named the product Ariba AssetGuard. Templates use `{{ product_name }}`; documents may say AssetGuard for short.
- Not done or not tested: the Show password button was not clicked in a browser.
- Next: step 1.3.

## 2026-12-31 | step 1.2 | Claude Opus 5.6 | finished

- Done: unique emails, one active switch, protected last Super Admin, sign-in limit.
- Good to know: change users only through `accounts/services/users.py`; it holds the locks and ends sessions. The Django admin is read-only for those fields.
- Good to know: failed `--parallel` tests also show false "connection is closed" errors. Run without it to see the real one.
- Good to know: activate and deactivate still work on GET; step 1.5 changes that.
- Not done or not tested: nothing is pushed, so CI has not run. The owner pushes after the serious defects are fixed, because the defect list would be public.
- Next: step 1.3.

## 2026-12-31 | step 1.1 | Claude Opus 5.6 | finished

- Done: development and tests use PostgreSQL 15 and `psycopg` 3; license check added; stricter Ruff rules in a separate commit.
- Good to know: run `make db-up` before tests. Two test runs at the same time collide on `test_assetguard`; use `manage.py test --parallel` instead.
- Good to know: `make license-check` reads every installed package, so use an environment with only this project's requirements.
- Good to know: the owner wants standard code and existing code extended, not rewritten.
- Not done or not tested: the new CI workflow has not run on GitHub.
- Next: step 1.2.

## 2026-12-31 | before step 1.1 | Claude Opus 5.6 | finished

- Done: project restructured, platform designed, 47 steps planned, defects recorded. No planned feature is built yet.
- Good to know: tests pass on Python 3.12. System Python 3.14 failed with Django 5.1; 5.2 worked. There is no virtual environment in the repository, so create one with `uv venv --python 3.12`.
- Good to know: app labels have no prefix, so old databases still work. Keep it that way.
- Good to know: the owner writes in Bangla and wants short, simple explanations.
- Not done or not tested: GitHub CI has never run, because nothing has been pushed. The skills have not been tried by another AI.
- Next: step 1.1.
