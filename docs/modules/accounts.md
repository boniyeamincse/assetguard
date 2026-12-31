# Accounts

## In short

Accounts decides who can sign in and what each person may do.

## Who uses it

| Person | What they do |
|---|---|
| Super Admin | Creates users and roles, gives roles, resets passwords, deactivates accounts |
| Someone with a role that includes "Manage users" | The same for users, but only with access they have themselves |
| Everyone | Signs in, edits their own profile, changes their password |

## Example

Rina joins as a developer. A Super Admin creates her account with the Software Team role, so she sees only work assigned to her. She then joins the Payments team as a Team Member and also sees that team's assets. When she leaves, the account is deactivated: she is signed out at once, and her past work stays in the history.

## How access is decided

A person's access is the sum of two parts:

```
account role                 +   role in each team
all records or own work only     that team's records only
```

| Part | Given on | Applies to |
|---|---|---|
| Account role, "All records" | The user page | Everything of the kinds the role names |
| Account role, "Only their own work" | The user page | See the table below |
| Team role | The team page | Records of that team. See [teams](teams.md) |

A person without a team works with the account role alone. Parts only add access; a team role never takes any away.

**Own work** means:

| Record | It is someone's own when |
|---|---|
| Vulnerability | It is assigned to them, they reported it, or they own its asset. To start or resolve work, it must be assigned to them |
| Asset | They are its project owner. They can also view an asset when a vulnerability on it is assigned to them |
| Team | They are a member |

### Built-in roles

| Role | Kind | Applies to | In short |
|---|---|---|---|
| Super Admin | Account | Everything | All permissions, always. Cannot be changed |
| Security Team | Account | All records | Reports, triages, assigns and retests; adds and edits assets |
| Software Team | Account | Own work | Fixes assigned vulnerabilities, comments, adds evidence |
| Project Owner | Account | Own work | Follows their assets, comments, reopens |
| Management Viewer | Account | All records | Reads all except evidence; changes nothing |
| Team Leader | Team | The team | Manages members, assigns the team's work |
| Team Member | Team | The team | Sees the team and its assets |

The full list per action is in the [permission table](../security/scanner-security.md#permissions).

### Own roles

A Super Admin can change the permissions of every role except Super Admin, and create new account roles and team roles, for example a report reader. Only a Super Admin can read the activity log. Changes apply from the next page someone opens.

- A role with any permission in an area can also view that area
- A built-in role keeps its name and cannot be deleted
- A role in use cannot be deleted; give its users another one first

### No one gives more than they have

ACC-8 closes the usual ways to gain access. Someone who is not a Super Admin cannot:

- create or edit a role that has a permission they lack, or that applies to all records when theirs does not
- give such a role, to others or to themselves
- edit, deactivate, delete or reset the password of someone with more access, including access from a team role

## Information it keeps

- **User:** name, email, role, contact details, and whether the account is active
- **Role:** name, description, kind (account or team), what it applies to, and its permissions

## Pages

| Page | Address | Permission |
|---|---|---|
| Sign in, sign out | `/accounts/login/` | None |
| Forgot password, choose a password with an emailed link | `/accounts/forgot-password/` | None; only when email is set up |
| My profile, change password | `/accounts/profile/` | Signed in |
| Users: list, details with access and teams, add, edit, delete, and the actions below | `/accounts/users/` | `users.manage` |
| Download the users as CSV | `/accounts/users/export/` | `users.manage` |
| Roles: list, add, edit, delete | `/accounts/roles/` | `roles.manage` |

All of these except the profile are in the **User Management** menu. Each person sees only the links they may use.

### Manage users

| To do | Where |
|---|---|
| Find users | The list: search, or filter by role, status and department. The boxes at the top are filters too |
| See who never signed in, or still has a temporary password | The boxes at the top of the list |
| Find accounts nobody has used for 90 days | Menu > Unused Accounts. Deactivate those that are no longer needed |
| Let access end on a date, for example for an intern | "Access ends on" when adding or editing the user. They can sign in on that day, and are signed out after it |
| Add a user, and put them into teams at once | Menu > Add User |
| Invite a user by email | Tick "Email an invitation" while adding them. They choose their own password with a link. Needs [email](../deployment/deployment_and_troubleshooting.md#configuration) |
| Send a new link | The user's page > Email a Password Link |
| Edit details or the role, see access and teams | The buttons in each row, or the user's page |
| Reset a password | The user's page. A temporary password is shown once |
| End all sessions, for example after a lost laptop | The user's page > Sign Out Everywhere. The password stays the same; reset it if others may know it |
| Change several users | Tick them on the list, choose activate, deactivate, sign out or change role, then Apply |
| Download the list | Export CSV. It uses the current filters |

An action for several users changes everyone it can and names the others with the reason. It never changes your own account.

**Deactivate or delete?**

| | Deactivate | Delete |
|---|---|---|
| Can sign in | No | No |
| Can be undone | Yes, with Activate | No |
| Name in the history | Stays | Lost |
| Teams and notifications | Stay | Deleted |
| Assigned work and owned assets | Stay with the person | Left with nobody |

Deactivate people who leave. Delete only accounts made by mistake.

## Rules

- [Access rules](../product/rules.md#1-access-rules) ACC-1 to ACC-10
- An email belongs to one user only
- A password set by an administrator is temporary: the user must change it after signing in
- Changing your own email needs your current password
- An emailed link works once and for 24 hours. It stops working when the password or email changes, or the account ends
- "Forgot your password?" gives the same answer for every address, so that nobody learns who has an account. At most 3 emails for an account in 15 minutes
- A Super Admin account cannot have an end date, so that the last administrator does not disappear
- After 5 failed sign-ins to one account from one address, wait 15 minutes. One account or one address alone is limited after 50

## For developers

| Need | Use |
|---|---|
| May this user do this? | `can(user, 'assets.edit', asset)`; without a record, "to at least one" |
| Stop when not permitted | `require(user, code, record)` |
| Records a user may see | `Asset.objects.allowed(user, 'assets.view')` |
| A page with a list or a form | `PermissionMixin` with `permission = '...'` |
| A page for one record | `RecordPermissionMixin` with `permission` and `visible`; gives 404 when hidden and 403 when forbidden |
| A function view | `@permission_required('...')` and `get_permitted(...)` |
| Hide a button | `{% can 'assets.edit' asset as editable %}` |
| May this user give this role? | `may_grant(actor, role, team)` |

These are in `backend/core/permissions/`. Never compare role names in code: roles can be changed.

**To add a permission:** add it to `catalog.py`, enforce it, and give it to built-in roles with a data migration. **To limit a new kind of record:** use a queryset based on `ScopedQuerySet` with the methods `own` and `of_teams`.

To add something to the page for a new user from another module, register a form in `accounts/extensions.py`; `teams` does this. Change users and roles only through `accounts/services/`. The services check the permission, lock the last Super Admin and end sessions. `change_many` runs one of them for several users.

## Works with

- **[teams](teams.md):** a user can belong to several teams, with a role in each
- **[audit](audit.md):** records sign-ins and account changes
- **[remediation](remediation.md):** returns the tasks of a deactivated user

## Progress

The user list shows a table on wide screens and individual cards on smaller screens. Select users to show bulk actions.

Working today: users, roles, permissions, and the record of every change in the [activity log](audit.md).
