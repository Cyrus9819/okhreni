# Development, CI, and Deployment Plan

## 1. Local development

Use Docker Compose to run the services needed for local development:
- Frontend development server or frontend container.
- FastAPI backend.
- PostgreSQL database.

The exact ports and health checks will be documented in the implementation README. Avoid port conflicts with other projects.

Local development must use non-production data and test credentials.

## 2. Environment variables

Create `.env.example` with names and safe placeholder values only. Likely settings include:
- APP_ENV
- SECRET_KEY
- DATABASE_URL
- FRONTEND_ORIGIN
- PAYMENT_PROVIDER configuration placeholders
- IMAGE_STORAGE configuration placeholders
- EMAIL/SMS configuration placeholders if selected

Never commit a real `.env` file or real credentials.

## 3. Docker

- Use separate Dockerfiles for frontend and backend where appropriate.
- Use a PostgreSQL official image with a named persistent volume for local development.
- Add health checks and service dependencies where useful.
- Use non-root users in application containers where practical.
- Do not bake secrets into images.
- Pin base image versions deliberately.
- Document how to start, stop, inspect logs, and reset local data.
- Explain clearly that removing a container is different from deleting a persistent database volume.

## 4. Database operations

- Use Alembic migrations.
- Back up before production migrations.
- Test migrations against a staging copy.
- Never use automatic schema creation as a production migration strategy.
- Document backup frequency, retention, encryption, and restoration tests.

## 5. Git and GitHub workflow

- Use a private GitHub repository.
- Keep `main` protected.
- Develop on short-lived feature branches or a shared development branch with review.
- Commit logical, reviewable changes.
- Use pull requests and required CI checks.
- Never commit credentials, customer exports, database dumps, or private keys.
- Review Codex changes before merging.

## 6. CI/CD

Initial GitHub Actions pipeline should:
- Install locked dependencies.
- Run backend lint/format checks and tests.
- Run frontend lint/type checks and build.
- Validate Docker Compose configuration.
- Run security/dependency checks where practical.

Initially, CI should test and report results only. Do not automatically deploy production until the owner explicitly approves the release process.

## 7. Hosting and production

Hosting provider is TBD. Compare total cost, Nepal customer latency, reliability, database persistence, backups, support, and operational complexity before choosing.

Production requirements:
- HTTPS.
- Secure secrets configuration.
- Persistent managed or properly backed-up PostgreSQL.
- Restricted database access.
- Logs and basic monitoring.
- Backup and restore procedure.
- Health checks.
- Error alerting.
- Rollback plan.
- Staging environment before production.

## 8. Deployment acceptance

- Staging has passed the release gates in `TEST_PLAN.md`.
- Owner has accepted the site.
- DNS, domain, payment credentials, email/SMS, and image storage are configured.
- Backups are verified.
- Rollback has been rehearsed.
- Production deployment is explicitly approved.

Do not choose paid services or create billable cloud resources without presenting expected costs and obtaining approval.
