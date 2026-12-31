# Accounts

## In short

Accounts decides who can sign in and which role each person has.

## Who uses it

| Person | What they do |
|---|---|
| Super Admin | Creates users, sets roles, resets passwords, deactivates accounts |
| Everyone | Signs in, edits their own profile, changes their password |

## Example

Rina joins as a developer. A Super Admin creates her account with the Software Team role. When she leaves, the account is deactivated: she is signed out at once, her open tasks return to her team, and her past work stays in the history.

## Information it keeps

- **User:** name, email, role, contact details, and whether the account is active
- **Role:** one of Super Admin, Security Team, Software Team, Project Owner or Management Viewer

## Pages

| Page | Purpose |
|---|---|
| Sign in, sign out | `/accounts/login/` |
| My profile, change password | `/accounts/profile/` |
| User list, add, edit, reset password, deactivate | `/accounts/users/`, Super Admin only |

## Rules

- [Access rules](../product/rules.md#1-access-rules): what each role may do
- An email belongs to one user only
- At least one active Super Admin must always remain
- A password set by a Super Admin is temporary: the user must change it after signing in
- Changing your own email needs your current password
- After 5 failed sign-ins to one account from one address, wait 15 minutes. One account or one address alone is limited after 50

## Works with

- **[teams](teams.md):** a user can belong to several teams
- **[audit](audit.md):** records sign-ins and account changes
- **[remediation](remediation.md):** returns the tasks of a deactivated user

## Progress

Working today. Still to come: permissions for each role in step 1.4, and sign-ins in the audit log in step 1.6 of [phase 1](../development/plan/phase-1.md).
