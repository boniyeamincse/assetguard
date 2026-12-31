# Teams

## In short

Teams groups people who fix problems together, and names their leaders.

## Who uses it

| Person | What they do |
|---|---|
| Super Admin | Creates teams, adds members, chooses leaders |
| Team leader | Gives work to members |
| Engineer | Sees the team they belong to |

## Example

The Payments team has four engineers and two leaders. When one leader is on holiday, the other can still assign and review work.

## Information it keeps

- **Team:** name, type, status, and whether fixes need a review
- **Membership:** who is in the team, whether they lead it, and since when

## Pages

| Page | Purpose |
|---|---|
| Team list | `/teams/` |
| Team detail | Members and leaders |

## Rules

- REM-2: a leader assigns work only to members of their own team. See [Remediation](../product/rules.md#6-remediation)
- Leading one team gives no rights in another

## Works with

- **[accounts](accounts.md):** provides the people
- **[assets](assets.md):** a team is responsible for assets
- **[remediation](remediation.md):** a task belongs to one team

## Progress

Teams and members work today. Leaders are added in step 1.3 in [phase 1](../development/plan/phase-1.md).
