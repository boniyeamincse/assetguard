# Users, Teams and Roles

How to decide who sees and does what.

## The idea

Everyone has one **account** with one **account role**. An account can work alone, or join one or more **teams**. In each team it has a **team role**.

| Someone has | They may |
|---|---|
| Only an account | What their account role allows |
| An account and a team | The same, plus what their team role allows, for that team's assets and vulnerabilities |
| An account and several teams | The same, with a separate role in each team |

Roles only add access. Joining a team never takes any away.

## Set up your organisation

Do this in order; each step uses the one before.

1. **Look at the roles.** User Management > Roles & Permissions. Open "permissions" in a row to see what a role may do. The built-in roles suit most organisations.
2. **Create the accounts.** User Management > Add User. Choose the account role. The person must choose a new password after signing in.
3. **Create the teams.** User Management > Teams > Create Team. Tick the people who belong to it.
4. **Choose the leaders.** On the team page, set a member's role to Team Leader. A team can have several.
5. **Give the teams their assets.** Edit each asset and choose its software team, security team and project owner. Until you do, members and owners see nothing there.

## Which account role?

| The person | Role | They see |
|---|---|---|
| Runs the installation | Super Admin | Everything. Keep at least two such accounts |
| Finds and checks vulnerabilities | Security Team | All assets and vulnerabilities |
| Fixes vulnerabilities | Software Team | Work assigned to them, and their teams' assets |
| Is responsible for a system | Project Owner | Assets where they are the project owner |
| Follows progress | Management Viewer | Everything except evidence, without changing anything |

## Create your own role

Only a Super Admin can open the Activity Log. To create a role for reading reports, follow these steps.

1. User Management > Roles & Permissions > New account role
2. Name: Auditor. Applies to: All records
3. Tick "View vulnerabilities" and "Create reports and downloads"
4. Save, then give the role to a user on the Users page

Choose **New team role** instead when the extra permission should count only inside a team. Example: "Security Champion", with "Record retest results".

| "Applies to" | Means |
|---|---|
| All records | Every asset, vulnerability and team |
| Only their own work | Vulnerabilities assigned to them or reported by them, assets they own, and their teams |

## Lead a team

A Team Leader can:

- add people to the team and remove them
- make a member another leader
- see all vulnerabilities of the team and assign them to members

A leader cannot delete the team, switch it off, or give a role with more access than their own.

## Questions

| Question | Answer |
|---|---|
| Why does a new developer see an empty list? | Nothing is assigned to them yet, and no asset belongs to their team |
| Why do I get "You may not do this"? | Your roles do not include the action. Ask an administrator or your team leader |
| Why do I get "Not found" for a link someone sent me? | The record does not exist, or you have no access to it. The page does not say which |
| Why can I not edit a certain user? | They have access that you do not have |
| Why does the asset show fewer vulnerabilities than for my colleague? | Numbers include only what you may see |
| When does a changed role take effect? | From the next page the person opens |
| What happens when someone leaves? | Deactivate the account. They are signed out at once and their history stays |
| Can I delete a role? | Yes, if you created it and nobody has it |

The exact list for each role is in the [permission table](../security/scanner-security.md#permissions).
