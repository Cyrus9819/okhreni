# OKHRENI — Project Specification

## Current review path

Start with [consolidated requirements](REQUIREMENTS.md), [business decisions](DECISIONS_AND_OPEN_QUESTIONS.md), [open questions](OPEN_QUESTIONS.md), [roadmap](ROADMAP.md) and [acceptance tests](TEST_PLAN.md). The original documents below supply compatible detail. Updated rules take precedence only where the register records a change. [Repository architecture](../docs/ARCHITECTURE.md) describes implementation evidence.

This folder contains the initial product, architecture, engineering, security, testing, and deployment specifications for the OKHRENI e-commerce platform.

## Project goal

Build a professional, mobile-first e-commerce website for a Nepal-based calisthenics equipment business. Customers can discover products, place orders, pay using supported Nepal payment methods, and track order progress. The business owner can manage products, inventory, orders, customers, and reporting through a protected admin dashboard.

## Proposed technology

- Frontend: React + TypeScript + Vite
- Styling: Tailwind CSS (subject to final design implementation)
- Backend: Python + FastAPI
- Database: PostgreSQL
- ORM and migrations: SQLAlchemy 2.x + Alembic
- Validation: Pydantic
- Local development: Docker + Docker Compose
- Source control: Git + GitHub
- CI: GitHub Actions
- Product image storage: Cloudinary or S3-compatible object storage (decision pending)

Use a modular monolith. Do not introduce microservices unless a documented requirement justifies them.

## Documents

| Document | Purpose |
|---|---|
| `PROJECT_BRIEF.md` | Business purpose, scope, assumptions and success criteria |
| `FEATURES.md` | Customer and admin feature requirements |
| `ARCHITECTURE.md` | System structure and request flows |
| `DATABASE_DESIGN.md` | Initial data model and integrity rules |
| `API_SPECIFICATION.md` | Initial API contract |
| `DESIGN_GUIDE.md` | Visual and interaction direction |
| `SECURITY.md` | Security requirements and threat controls |
| `TEST_PLAN.md` | Verification strategy and acceptance tests |
| `DEPLOYMENT.md` | Local, CI and production deployment approach |
| `DECISIONS_AND_OPEN_QUESTIONS.md` | Confirmed decisions, assumptions and unresolved questions |
| `AGENTS.md` | Persistent instructions for Codex and other coding agents |

## Status

These documents are a starting specification, not proof that the system is implemented or production-ready. Items marked **TBD** or **ASSUMPTION** must be confirmed before the relevant feature is finalised.

## Working rules

1. Read `AGENTS.md` and all relevant specification documents before making changes.
2. Work in small, reviewable milestones.
3. Do not invent business rules, payment credentials, shipping rates, legal policies, or provider API behaviour.
4. Keep secrets out of source control and documentation.
5. Never claim a feature or test works unless it has actually been run and verified.
6. Do not deploy to production without explicit owner approval.
