# Teams

## In short

Teams joins several people, each with their own account, so they can look after assets and fix problems together.

## Who uses it

| Person | What they do |
|---|---|
| Super Admin | Creates, edits and deletes every team |
| Someone who may create teams | Creates a team, chooses its people and becomes its leader |
| Team leader | Adds and removes members, gives them roles, assigns the team's work |
| Team member | Sees the team, its people and its assets |

## Example

The Payments team has four engineers and two leaders. When one leader is on holiday, the other can still assign work. Karim leads Payments and is also an ordinary member of Portal. He manages people in Payments, but in Portal he only sees the team and its assets.

## How a team gives access

Each member has one role in the team. It adds to what their own account may do, and only for the team's records:

| Record | It belongs to a team when |
|---|---|
| Asset | The team is its software team or security team |
| Vulnerability | It is assigned to the team, or its asset belongs to the team |

| Team role | May do in the team |
|---|---|
| Team Leader | See the team's assets, vulnerabilities and evidence; assign work to members; comment; add evidence; manage members |
| Team Member | See the team and its assets. Vulnerabilities come from their account role: the ones assigned to them |

A Super Admin can change these two, or add team roles such as "Team Security Champion" that may also retest. See [roles](accounts.md#how-access-is-decided).

| Combination | Result |
|---|---|
| Account only, no team | What the account role allows |
| Account and one team | The account role everywhere, plus the team role in the team |
| Account and several teams | The same, with a separate role in each team |

## Common tasks

| Task | How |
|---|---|
| Create a team | People > Teams > Create Team. Choose a name, a type and people. They join as Team Member |
| Add people later | Team page > Add Member. Choose one role and several people |
| Change someone's role | Team page > choose the role in their row > save |
| Make a team responsible for an asset | Edit the asset and choose it as software or security team |
| Pause a team | Edit it and set it to Inactive. Its roles give no access until it is active again |

## Information it keeps

- **Team:** name, type, description and status
- **Membership:** who is in the team, their role in it, and since when. The date is empty for people who joined before it was stored

## Pages

| Page | Address | Permission |
|---|---|---|
| Team list | `/teams/` | `teams.view`; people see their own teams |
| Team detail, members and their roles | `/teams/<id>/` | `teams.view`; changing members needs `teams.manage` |
| Create | `/teams/create/` | `teams.create` |
| Edit | `/teams/<id>/edit/` | `teams.manage` |
| Delete | `/teams/<id>/delete/` | `teams.delete` |

## Rules

- ACC-8: a leader cannot give, change or remove a team role with more access than their own
- ACC-10: leading one team gives no rights in another; an inactive team gives no access
- REM-2: a leader assigns work only to members of their own team. See [Remediation](../product/rules.md#6-remediation)
- A person is in a team once, with one role. A team may have several leaders, or none
- Whoever creates a team leads it, unless they already manage every team
- Only someone who manages every team can change a team's status: a leader would lose the team
- Only active users can be added

## For developers

Change teams only through `apps/teams/services.py`. `Team.members` still works for reading. To add someone, create a `Membership`, because it holds the role.

New here? The [user guide](../user-guide/users-teams-and-roles.md) explains the setup step by step.

## Works with

- **[accounts](accounts.md):** provides the people and the roles
- **[assets](assets.md):** a team is responsible for assets
- **[remediation](remediation.md):** a task belongs to one team

## Progress

Team lists and reports count members in the team query. The setting for reviewing fixes comes with reviews in [phase 4](../development/plan/phase-4.md).
