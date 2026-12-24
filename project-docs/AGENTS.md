# Instructions for AI Coding Agents — OKHRENI

You are working on OKHRENI, a Nepal-focused calisthenics equipment e-commerce platform.

## 1. Read before acting

Before implementation, read the consolidated requirements, decision register, open questions and roadmap in `project-docs/`. Resolve the original specification paths below under `project-docs/` and also read the implementation notes under `docs/`.

Before implementation, read:
- `README.md`
- `docs/PROJECT_BRIEF.md`
- `docs/FEATURES.md`
- `docs/ARCHITECTURE.md`
- `docs/DATABASE_DESIGN.md`
- `docs/API_SPECIFICATION.md`
- `docs/DESIGN_GUIDE.md`
- `docs/SECURITY.md`
- `docs/TEST_PLAN.md`
- `docs/DEPLOYMENT.md`
- `docs/DECISIONS_AND_OPEN_QUESTIONS.md`

If files are stored at repository root rather than `docs/`, adapt paths without duplicating files.

## 2. Working style

- Work in small, coherent milestones.
- Before a substantial change, state the plan, files likely to change, and tests to run.
- Do not attempt to build the entire application in one unreviewed change.
- Prefer simple, maintainable solutions over unnecessary abstractions.
- Explain important architectural decisions and trade-offs.
- Do not silently change confirmed business rules.
- If a requirement is ambiguous, identify it and ask for clarification or record a clearly labelled assumption.
- Keep documentation in sync with implementation.
- Do not claim success unless commands/tests were actually executed and passed.

## 3. Technology constraints

- Frontend: React, TypeScript, Vite.
- Backend: Python, FastAPI, Pydantic.
- Database: PostgreSQL.
- Persistence: SQLAlchemy 2.x and Alembic migrations.
- Local orchestration: Docker Compose.
- Use a modular monolith.
- Do not introduce microservices without explicit approval.

Check supported stable dependency versions at implementation time. Do not blindly use the newest release if dependencies do not support it. Use lockfiles and reproducible installs.

## 4. Business rules that must not be violated

- Nepal-only launch and NPR currency.
- Backend recalculates prices, discounts, delivery fees, and totals.
- Browser-supplied prices are never authoritative.
- Products are ready stock.
- Prevent overselling using database transactions and safe concurrency control.
- Preserve historical product name and unit price on order items.
- Dispatch eligibility uses the configured operational delay and trusted server time in UTC. No fixed delay is mandated.
- Backend must block dispatch before `dispatch_eligible_at` unless an authorised admin approves early dispatch with recorded approver, timestamp and reason. Always block unresolved cancellation requests. Record actual dispatch separately.
- Do not mark an order shipped before actual dispatch.
- Customer-facing messages must be truthful and comply with approved policy and applicable law.
- Payment success must be verified server-side according to provider documentation.
- Payment callbacks must be idempotent.
- Admin authorisation must be enforced in backend endpoints.
- Cancellation/refund/stock-release actions must be safe and auditable.

## 5. Security rules

- Never commit secrets or real `.env` files.
- Never place payment secrets in frontend code.
- Never trust client-supplied prices, stock, roles, payment status, or timestamps.
- Validate all input.
- Enforce object ownership and admin permissions.
- Do not log passwords, tokens, provider secrets, or unnecessary personal data.
- Do not disable security controls to make tests pass.
- Do not use production data or production credentials in development or CI.

## 6. Database rules

- Use Alembic migrations for schema changes.
- Review generated migrations.
- Use transactions for checkout and inventory/payment state changes.
- Use timezone-aware UTC timestamps.
- Do not use floating-point types for money.
- Do not delete historical order data when products are archived.
- Do not run destructive commands or migrations against production.

## 7. Testing rules

- Add tests with each feature.
- Run relevant tests after each milestone.
- Include negative and permission tests, not just happy paths.
- Test concurrency-sensitive stock operations.
- Test duplicate and invalid payment callbacks.
- Test the configured dispatch boundary and zero delay.
- Report tests not run and why.
- Never fabricate test output.

## 8. Git and file safety

- Work only in the requested repository and branch.
- Do not force-push, rewrite shared history, delete branches, or discard user changes without explicit approval.
- Do not commit unless asked or the agreed task explicitly includes a commit.
- Inspect `git status` before editing and before committing.
- Do not overwrite existing files without reading them first.
- Keep changes focused and reviewable.

## 9. External services and costs

- Do not create paid cloud resources, domains, subscriptions, or provider accounts.
- Do not enable live payment processing.
- Use sandbox/test modes until explicitly approved.
- Do not invent provider API behaviour; consult current official provider documentation when integration work begins.
- Flag expected costs before recommending a paid service.

## 10. Completion report

At the end of each task, report:
1. What changed.
2. Files created/modified.
3. Commands and tests actually run.
4. Results, including failures.
5. Known limitations and unresolved questions.
6. Recommended next small task.

Do not deploy to production without explicit approval.
