# AssetGuard Documentation

## Scanner platform (planned)

These documents define the next version of AssetGuard. **The scanner is not built yet**; the [roadmap](product/roadmap.md) shows the order of work.

| Document | Question it answers |
|---|---|
| [Product requirements](product/requirements.md) | What are we building, and for whom? |
| [Remediation management](product/remediation.md) | How do team leaders and engineers plan, fix and verify? |
| [User interface](product/ui.md) | Which pages exist, and what does each one do? |
| [Roadmap](product/roadmap.md) | What is built first, and when is each phase done? |
| [Platform architecture](architecture/platform.md) | Which services run, and how do they work together? |
| [Scanner engine](architecture/scanner-engine.md) | How does a scan work, from target to vulnerability? |
| [Database design](architecture/database.md) | What is stored, and how are duplicates avoided? |
| [Business rules](product/rules.md) | How must statuses, severity, deadlines, risk and detection behave? |
| [Dashboards and charts](product/dashboard.md) | What does each role see, and how is it drawn? |
| [Development plan](development/plan/README.md) | What is built next, step by step? |
| [Backend modules](development/backend-modules.md) | What does each module own, and what is wrong today? |
| [Architecture decisions](architecture/decisions.md) | Why was each major choice made? |
| [Installation and operations](deployment/installation-and-operations.md) | How is it installed, updated, backed up and kept running? |
| [Scanner security](security/scanner-security.md) | How is the scanner kept safe and used only with permission? |
| [Licensing policy](legal/licensing-policy.md) | Which code may be used, and which may not? |

## Current application

| Document | Contents |
|---|---|
| [Architecture overview](architecture/overview.md) | Code layout and models today |
| [Features](user-guide/features.md), [workflows and roles](user-guide/workflows.md) | User guide |
| [Deployment and troubleshooting](deployment/deployment_and_troubleshooting.md) | Installation and settings |
| [Development workflow](development/workflow.md) | Building, testing and releasing |
| [Security notes](security/README.md) | Protections in place and known limitations |
| [Specification v2.0](architecture/specification.md) | Original specification. Where it differs from the scanner platform documents, those take precedence. |
