# Workflows, Roles & Policies

This document outlines the operational procedures, access controls, and scoring algorithms built into AssetGuard.

## User Roles & Permissions

See [Users, teams and roles](users-teams-and-roles.md).

## Vulnerability Workflow

### Normal Workflow
```
New → Triaged → Assigned → In Progress → Fixed 
→ Ready for Retest → Retesting → Verified Fixed → Closed
```

### Failed Retest Workflow
```
Ready for Retest → Retesting → Reopened → Assigned 
→ In Progress → Fixed → Ready for Retest
```

### Resolution and review

- For a manual report, choose **Resolve and request retest** or **Resolve and auto-close in 10 days**. Both record the fix first. Reopening cancels the timer.
- Start a retest before recording its result. A pass allows closure. A partial fix goes back to the retest queue. A failure needs a reason and reopens the record.
- Rejection and risk acceptance are available from New, Triaged, Assigned, In Progress and Reopened. Give a reason for either choice. Only a Super Admin can accept risk, with an end date up to one year ahead.
- Give a reason when reopening a record. The worker closes due reports and reopens expired risk acceptances every hour. The assigned person is reminded once, in the last day before an auto-close.

## SLA Policy

Recommended response times for handling vulnerabilities based on severity:
- **Critical**: 24-48 hours
- **High**: 3-7 days
- **Medium**: 15 days
- **Low**: 30 days
- **Informational**: Best effort

## Risk Score Calculation

The asset risk score is calculated dynamically based on the severity of its open vulnerabilities.

Formula:
```
(Critical Open × 10) + (High Open × 7) + (Medium Open × 4) + (Low Open × 2) + (Informational Open × 1)
```

Risk ratings threshold:
- **0-10**: Low Risk
- **11-30**: Medium Risk
- **31-60**: High Risk
- **61+**: Critical Risk
