# Introduction

This page explains AssetGuard in plain words. No technical knowledge is needed.

> **Today:** AssetGuard tracks assets and vulnerabilities entered by hand. **Planned:** the scanner, team task management and one-command installation described below. The [roadmap](../product/roadmap.md) shows the order.

## The problem

An organisation has many computers, servers and websites. Some have security weaknesses that an attacker could use. Three questions are hard to answer:

1. What do we have?
2. What is wrong with it?
3. Who is fixing it, and is it really fixed?

Often each question needs a different tool. AssetGuard answers all three in one place, on the organisation's own server.

## How it works

```mermaid
flowchart LR
    A[1. Add an IP<br/>or domain] --> B[2. Approve]
    B --> C[3. Scan]
    C --> D[4. See assets<br/>and problems]
    D --> E[5. Give work<br/>to a team]
    E --> F[6. Fix]
    F --> G[7. Check again]
    G -->|still there| F
    G -->|gone| H[Done]
```

## A short story

1. **Karim**, from the Security Team, adds the network `10.0.0.0/24`.
2. **Nadia**, the Super Admin, confirms the organisation owns it and approves.
3. AssetGuard scans it and finds 18 computers. One has an outdated web server: a **High** severity problem.
4. Karim confirms the problem and gives it to the Payments team. The deadline is 7 days.
5. **Sumi**, the team leader, assigns it to **Rina**.
6. Rina reads the fix steps, updates the web server and submits her work.
7. Sumi reviews it. AssetGuard then checks the server again. The problem is gone, so the task closes by itself.
8. The manager sees on the dashboard that the risk went down.

If the problem were still there, the task would return to Rina automatically.

## Who does what

| Person | Main job |
|---|---|
| Super Admin | Gives permission and manages the system |
| Security Team | Finds and confirms problems |
| Team leader | Shares out the work and reviews it |
| Engineer | Fixes problems |
| Project Owner | Follows their own systems |
| Management Viewer | Follows the overall situation |

## What it does not do

- Scan anything without permission
- Attack or damage systems
- Send information outside the organisation
- Guarantee that a system is safe. It shows the problems it found, and says when a check was incomplete

## Next

- Unknown word? See the [glossary](glossary.md).
- Want to see each part? See the [modules](../modules/README.md).
