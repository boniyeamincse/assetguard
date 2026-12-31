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
