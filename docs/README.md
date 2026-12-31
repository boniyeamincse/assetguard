# AssetGuard Documentation

**New here? Read the [introduction](overview/introduction.md).** It explains everything in plain words.

> The scanner and team task management are **planned, not built yet**. Each page says what exists today. Progress is in [TASKS.md](../TASKS.md).

## Find your path

| I want to | Read, in this order |
|---|---|
| Understand AssetGuard | [Introduction](overview/introduction.md), [glossary](overview/glossary.md), [modules](modules/README.md) |
| Use it today | [Features](user-guide/features.md), [users, teams and roles](user-guide/users-teams-and-roles.md), [workflows](user-guide/workflows.md) |
| Install it today | [Deployment and troubleshooting](deployment/deployment_and_troubleshooting.md) |
| Decide what to build | [Requirements](product/requirements.md), [rules](product/rules.md), [roadmap](product/roadmap.md) |
| Develop it | [Contributing](../CONTRIBUTING.md), [current system](architecture/current-system.md), [modules](modules/README.md), [plan](development/plan/README.md) |
| See progress | [TASKS.md](../TASKS.md), [AI_LOG.md](../AI_LOG.md) |
| Develop it with AI | [AGENTS.md](../AGENTS.md) |
| Review its security | [Scanner security](security/scanner-security.md), [security notes](security/README.md), [known defects](development/known-defects.md) |

## Folders

| Folder | Contents |
|---|---|
| `overview/` | [Introduction](overview/introduction.md) and [glossary](overview/glossary.md) |
| `modules/` | [One page for each part](modules/README.md), all with the same sections |
| `product/` | What we build: [requirements](product/requirements.md), [rules](product/rules.md), [pages](product/ui.md), [dashboards](product/dashboard.md), [roadmap](product/roadmap.md) |
| `architecture/` | How it is built: [current system](architecture/current-system.md), [planned platform](architecture/platform.md), [scanner engine](architecture/scanner-engine.md), [database](architecture/database.md), [decisions](architecture/decisions.md) |
| `security/` | [Current protections](security/README.md) and [scanner security](security/scanner-security.md) |
| `deployment/` | [Install today](deployment/deployment_and_troubleshooting.md) and the [planned installer](deployment/installation-and-operations.md) |
| `development/` | [Plan](development/plan/README.md), [known defects](development/known-defects.md), [Docker workflow](development/workflow.md) |
| `user-guide/` | [Features](user-guide/features.md), [users, teams and roles](user-guide/users-teams-and-roles.md) and [workflows](user-guide/workflows.md) of the current version |
| `legal/` | [Licensing policy](legal/licensing-policy.md) |
| `api/` | [API status](api/README.md) |
| `archive/` | Old documents, kept for history: [specification v2.0](archive/specification-v2.md), [build summary](archive/build-summary.md) |

## Writing rules

- One fact lives in one place. Other pages link to it.
- Start with what the reader needs, in short sentences and common words. Explain a technical word, or add it to the glossary.
- Say clearly whether something exists or is planned.
- A new module page uses the same sections as the others. Run `make docs-check` in `backend/`; it finds broken links and missing sections.
