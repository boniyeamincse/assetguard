# AssetGuard
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
![Python 3.12](https://img.shields.io/badge/Python-3.12+-green.svg)
![Django 5.x](https://img.shields.io/badge/Django-5.x-092E20.svg)
![Docker Ready](https://img.shields.io/badge/Docker-Ready-2496ED.svg)

<p align="center">
  <img src="images/project01.png" alt="AssetGuard Dashboard" width="100%">
</p>

Cybersecurity Asset, Bug & Vulnerability Tracking System

## Overview
AssetGuard is a comprehensive web-based platform designed for modern Security Operations Centers (SOCs). It enables security teams to seamlessly report vulnerabilities, track remediation progress across software teams, and manage retest workflows across multiple assets.

## 🚀 Key Features

* **Cyber-Enterprise Dashboard:** A beautifully designed glassmorphic UI giving you real-time visibility into your security posture.
* **Vulnerability Tracking:** Complete lifecycle management from identification to remediation and re-testing.
* **RBAC & Team Management:** 5 tailored access levels to strictly control what your developers, security researchers, and admins can view and edit.
* **Dynamic SLA Enforcement:** Automated tracking of remediation deadlines based on severity levels.
* **Comprehensive Audit Logs:** Immutable record of every administrative action, user modification, and vulnerability update.
* **Exportable Reports:** Generate detailed PDF vulnerability reports instantly.

## 📚 Official Documentation

All detailed documentation has been organized into our `docs/` folder:

- 🚀 **[Features & Modules](docs/features.md)**: Explore the core Django apps, security integrations, and performance optimizations.
- 👥 **[Workflows & Roles](docs/workflows.md)**: Learn about the 5 RBAC roles, the vulnerability lifecycle, and SLA policies.
- 🏗️ **[Architecture & Models](docs/architecture.md)**: Understand the database schema and URL routing structure.
- ⚙️ **[Deployment & Troubleshooting](docs/deployment_and_troubleshooting.md)**: Find instructions on configuration, Gunicorn deployment, and debugging.

---

## 🐳 Docker Setup (Recommended)

AssetGuard is containerized into a **Single All-In-One Image**. The Python environment, Gunicorn web server, and a dedicated PostgreSQL database are bundled together inside a single lightweight container, requiring zero external configuration.

### 1. Run via Docker Hub
As an open-source project, the fully built image is publicly available on Docker Hub. You can pull and run the entire platform on any server or machine with these commands:

```bash
docker pull boniyeamin/assetguard:latest
docker run -d -p 8001:8001 --name assetguard boniyeamin/assetguard:latest
```

### 2. Create the Admin Account
Once the container is running, execute this command to safely generate your superuser account:
```bash
docker exec assetguard bash -c "export DATABASE_URL=postgres://assetguard:assetguard@127.0.0.1:5432/assetguard && python manage.py shell -c \"from django.contrib.auth import get_user_model; User = get_user_model(); User.objects.create_superuser('admin', 'admin@example.com', 'admin123') if not User.objects.filter(username='admin').exists() else None\""
```

You can now log in at `http://localhost:8001/` with Username: `admin`, Password: `admin123`.

---

## 💻 Manual Local Setup

If you wish to develop or run the project locally without Docker:

### 1. Clone the repository
```bash
git clone https://github.com/boniyeamincse/assetguard.git
cd assetguard
```

### 2. Create and activate a virtual environment
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Setup Environment Variables
Copy the example file and configure your `.env`:
```bash
cp .env.example .env
```

### 5. Run migrations and seed demo data
```bash
python manage.py migrate
python manage.py seed_data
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
