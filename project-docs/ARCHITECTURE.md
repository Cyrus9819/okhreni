# System Architecture

## Target flow amendments

Apply [R2–R11](REQUIREMENTS.md) to the original flows below. The checkout flow must account for pre-order reservations and manual delivery confirmation. Dispatch checks must accept only recorded authorised timing exceptions and always block unresolved cancellations.

**Engineering recommendation.** Use trusted server time and transactional inventory operations. Evaluate expiry whenever availability changes or a reservation is used so delayed cleanup cannot retain expired stock. Coordinate confirmation, logout, resumption, order conversion, cancellation and dispatch across devices. Keep retries idempotent and distinguish a new Yes from replay of an earlier action. Resolve [Q2–Q5](OPEN_QUESTIONS.md) before choosing timer precedence or a cleanup mechanism.

## 1. Architectural style

Use a modular monolith. Keep one deployable FastAPI backend and one PostgreSQL database, with a React frontend. Organise code by domain and responsibility. Do not split into microservices without a demonstrated need.

## 2. High-level components

```text
Customer browser
    |
    | HTTPS
    v
React + TypeScript storefront
    |
    | HTTPS / JSON API
    v
FastAPI backend
    |
    +---- Authentication and authorisation
    +---- Product and category domain
    +---- Cart and checkout domain
    +---- Order and cancellation domain
    +---- Inventory domain
    +---- Payment integration adapters
    +---- Admin and reporting domain
    |
    v
PostgreSQL

FastAPI backend ---- Image storage provider (TBD)
FastAPI backend ---- eSewa / Khalti (after merchant onboarding)
FastAPI backend ---- Courier provider (TBD; manual fulfilment initially)
```

The admin dashboard may be part of the same React application under protected `/admin` routes. Keep customer and admin UI modules clearly separated. Backend permissions remain authoritative.

## 3. Proposed repository structure

```text
okhreni/
├── AGENTS.md
├── README.md
├── docs/
│   ├── PROJECT_BRIEF.md
│   ├── FEATURES.md
│   ├── ARCHITECTURE.md
│   ├── DATABASE_DESIGN.md
│   ├── API_SPECIFICATION.md
│   ├── DESIGN_GUIDE.md
│   ├── SECURITY.md
│   ├── TEST_PLAN.md
│   ├── DEPLOYMENT.md
│   └── DECISIONS_AND_OPEN_QUESTIONS.md
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── types/
│   │   └── styles/
│   ├── public/
│   ├── package.json
│   └── Dockerfile
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── repositories/
│   │   └── integrations/
│   ├── alembic/
│   ├── tests/
│   ├── pyproject.toml
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
├── .gitignore
└── .github/
    └── workflows/
        └── ci.yml
```

This is a proposed structure, not a requirement to create empty folders prematurely. Codex should create only what is needed for each milestone.

## 4. Backend layering

- API/router layer: HTTP routes, request/response schemas, status codes, authentication dependencies.
- Service/domain layer: business rules such as checkout, cancellation, payment verification, inventory reservation, and order transitions.
- Repository/data-access layer: database queries where separation is useful.
- Model layer: SQLAlchemy persistence models.
- Integration layer: payment, image storage, email/SMS, and courier adapters.
- Core layer: configuration, security utilities, logging, and shared dependencies.

Avoid putting all business logic inside route handlers.

## 5. Key request flows

### Product browsing
1. Browser requests public product endpoint.
2. FastAPI validates query parameters.
3. Service fetches published products from PostgreSQL.
4. API returns a stable response schema.
5. React renders product cards.

### Checkout
1. Browser submits product IDs, quantities, customer and address information, and chosen payment method.
2. Authenticate account checkout or validate a guest review and its private capability.
3. Backend fetches current product prices and availability from the database.
4. Backend calculates subtotal, delivery fee, discounts, and total.
5. Backend atomically reserves stock and creates order/order items in a transaction.
6. Backend initiates payment if online payment is selected.
7. Payment provider response is verified server-side.
8. Order/payment state changes are persisted idempotently.
9. Browser displays the resulting order state; it does not decide whether payment succeeded.

### Dispatch
1. Admin requests dispatch.
2. Backend checks permissions and order state.
3. Backend checks the server-stored dispatch eligibility timestamp and unresolved cancellation state.
4. If eligible, admin records dispatch and tracking details.
5. Backend stores actual `shipped_at` and status history.

## 6. Configuration and environments

- Use environment variables for secrets and environment-specific settings.
- Commit `.env.example` with placeholders only.
- Use separate local, test, staging, and production configurations.
- Store timestamps in UTC; display local times in Asia/Kathmandu where appropriate.
- Use database migrations; do not rely on automatic table creation in production.

## 7. Background work

Start without a separate message broker unless a real requirement emerges. For time-sensitive correctness, enforce dispatch eligibility in the service layer at action time. If later adding scheduled notifications or cleanup, select a reliable job mechanism and document retries, monitoring, and idempotency.

## 8. API and frontend contract

- Use JSON over HTTPS.
- Version API routes under `/api/v1` unless a documented alternative is chosen.
- Use Pydantic response/request schemas; do not expose raw ORM models.
- Generate and review OpenAPI documentation.
- Keep frontend API calls in a dedicated service/client layer.
- Represent loading, empty, success, and error states explicitly.
