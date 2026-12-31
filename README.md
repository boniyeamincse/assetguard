# Ariba AssetGuard
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
![Python 3.12](https://img.shields.io/badge/Python-3.12+-green.svg)
![Django 5.2 LTS](https://img.shields.io/badge/Django-5.2_LTS-092E20.svg)
![Docker Ready](https://img.shields.io/badge/Docker-Ready-2496ED.svg)

<p align="center">
  <img src="backend/static/images/project01.png" alt="AssetGuard Dashboard" width="100%">
</p>

Cybersecurity Asset, Bug & Vulnerability Tracking System

## Overview
AssetGuard is a comprehensive web-based platform designed for modern Security Operations Centers (SOCs). It enables security teams to seamlessly report vulnerabilities, track remediation progress across software teams, and manage retest workflows across multiple assets.

## 🚀 Key Features

* **Cyber-Enterprise Dashboard:** A beautifully designed glassmorphic UI giving you real-time visibility into your security posture.
* **Vulnerability Tracking:** Complete lifecycle management from identification to remediation and re-testing.
* **RBAC & Team Management:** Single accounts, teams, and roles whose permissions you choose. Every page checks them. See [users, teams and roles](docs/user-guide/users-teams-and-roles.md).
* **Deadline Tracking:** Due dates on vulnerabilities, with overdue items on the dashboard and in reports.
* **Status History:** Every status change a user makes to a vulnerability is recorded with who made it and when.
* **Exportable Reports:** Generate detailed PDF vulnerability reports instantly.

## 📁 Project Structure

| Path | Contents |
|---|---|
| `backend/` | The Django application and its tests. Run `manage.py` and `make` from here. |
| `infra/` | Docker image and Compose files. Build from the repository root. |
| `docs/` | Documentation. |
| `TASKS.md` | Development progress. |
| `AI_LOG.md` | Handover notes between AI agents. |

## 📚 Official Documentation

Planned next: a complete, self-hosted vulnerability management solution with a built-in scanner for IP addresses and domains, and remediation planning for teams. See the [documentation index](docs/README.md) for its requirements, design and roadmap.

All detailed documentation has been organized into our `docs/` folder:

- 🚀 **[Features & Modules](docs/user-guide/features.md)**: Explore the core Django apps, security integrations, and performance optimizations.
- 👥 **[Users, Teams & Roles](docs/user-guide/users-teams-and-roles.md)**: Decide who sees and does what.
- 🔄 **[Workflows](docs/user-guide/workflows.md)**: The vulnerability lifecycle and SLA policies.
- 🏗️ **[Architecture & Models](docs/architecture/current-system.md)**: Understand the database schema and URL routing structure.
- ⚙️ **[Deployment & Troubleshooting](docs/deployment/deployment_and_troubleshooting.md)**: Find instructions on configuration, Gunicorn deployment, and debugging.
- 💻 **[Development Workflow](docs/development/workflow.md)**: A step-by-step guide on how to edit, build, test, and push Docker images.

---

## 🐳 Docker Setup (Recommended)

AssetGuard is containerized into a **Single All-In-One Image**. The Python environment, Gunicorn web server, and a dedicated PostgreSQL database are bundled together inside a single lightweight container, requiring zero external configuration.

### 1. Run via Docker Hub
As an open-source project, the fully built image is publicly available on Docker Hub. You can pull and run the entire platform on any server or machine with these commands:

```bash
docker pull boniyeamin/assetguard:latest
docker run -d -p 8001:8001 --name assetguard \
  -v assetguard-db:/var/lib/postgresql/data \
  -v assetguard-data:/data \
  boniyeamin/assetguard:latest
```

The two volumes hold the database, and the uploads plus generated secret key. Keep them when you replace the container.

### 2. First Login
On first start the container creates an administrator named `admin` with a random password, and prints it once in the logs:

```bash
docker logs assetguard | grep "Created administrator"
```

Open `http://localhost:8001/`, log in, and choose your own password when asked. To choose the credentials yourself, pass `-e ADMIN_USERNAME=... -e ADMIN_PASSWORD=...` to the first `docker run`.

See [Deployment & Troubleshooting](docs/deployment/deployment_and_troubleshooting.md) for all settings.

Or, from a clone of this repository: `docker compose -f infra/docker/docker-compose.yml up -d --build`.

---

## 💻 Manual Local Setup

If you wish to develop or run the project locally without Docker:

### 1. Clone the repository
```bash
git clone https://github.com/boniyeamincse/assetguard.git
cd assetguard/backend
```

### 2. Create and activate a virtual environment
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -r requirements/development.txt
```

### 4. Setup Environment Variables
Copy the example file, then start PostgreSQL. This needs Docker; to use your own PostgreSQL server, set `DATABASE_URL` in `.env` instead.
```bash
cp .env.example .env
make db-up
```

### 5. Run migrations
```bash
python manage.py migrate
python manage.py seed_data   # optional demo data with weak passwords; development only
```

### 6. Create a superuser & Run server
```bash
python manage.py createsuperuser
python manage.py runserver 8001
```

## Contributing
We welcome contributions from the open-source community! If you'd like to help improve AssetGuard, please read our [Contributing Guide](CONTRIBUTING.md) for details.

## License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
