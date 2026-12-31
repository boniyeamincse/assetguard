# Architecture Decisions

Decided 31 December 2026. To change one, add a new entry that names the entry it replaces.

### 1. Keep Python and Django as the core
The existing application, workflow and team knowledge stay useful. Tools in other languages run as separate processes behind one interface.

### 2. Combine bundled open-source tools with our own checks
Writing everything would take far longer and detect less. Using only existing tools would leave no control over quality. **Cost:** tools must be pinned, tested and updated.

### 3. Use only original or permissively licensed code
AssetGuard is an MIT-licensed project and must stay free to use and distribute. No code, rules or text come from commercial scanners. See the [licensing policy](../legal/licensing-policy.md).

### 4. Run separate services instead of one container
Scanning is heavy and handles untrusted data, so it is separated from the website and database. **Cost:** Docker Compose replaces the single `docker run` command; an install command hides this from users.

### 5. Use PostgreSQL as the job queue
Procrastinate avoids running Redis, and a scan and its job are saved in one transaction. **Cost:** SQLite can no longer be used for development. The project says it is looking for more maintainers, so jobs are started from one module to keep replacement possible.

### 6. Start with network discovery, then web scanning
The asset inventory comes from discovery, and web scanning needs to know which web servers exist.

### 7. Serve one organisation per installation
This keeps permissions simpler and safer. Several organisations use separate installations.

### 8. Keep Django templates and add htmx
Live progress is the only strongly interactive need. A separate frontend would add a second build and an API without a clear benefit now.

### 9. Keep one record for each vulnerability
Findings record each observation; the vulnerability holds ownership, status and history. This prevents duplicate work after every scan.

### 10. Make no outside connections by default
Target names and vulnerabilities are sensitive. Third-party lookups, public callback servers, telemetry and automatic updates are off.

### 11. Build remediation in, instead of integrating with Jira
The product promise is a complete solution in one installation, and automatic verification needs tasks and scan results in the same database. **Cost:** we maintain task features ourselves, so scope stays limited to fixing vulnerabilities.

### 12. Make team leader a role within a team
A global role could not express leading one team while being a member of another. A membership therefore has its own role, which counts only for that team.

### 13. Separate tasks from vulnerabilities
One upgrade can fix many vulnerabilities. A task tracks work; a vulnerability tracks security status, which changes on evidence rather than on someone moving a card.

### 14. Include HTTPS in the installation
Asking every administrator to set up a proxy makes installation harder and leaves some installations without encryption. Caddy is bundled, and can be turned off. **Cost:** one more service to keep updated.

### 15. Support one server with Docker Compose, not Kubernetes
Easy installation matters more than horizontal scaling for one organisation.

### 16. Update from the host, not from the web page
A button in the application would need control over Docker, and so over the server.

### 17. Keep our own roles instead of Django's groups
Django's permissions apply to a whole table. AssetGuard needs "this team's vulnerabilities" and "only assigned to me". Roles store a list of permissions, and one policy module turns them into database filters, so lists, counts and single records always agree. **Cost:** the Django admin does not know these roles, so it stays for Django superusers only.
