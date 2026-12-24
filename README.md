# OKHRENI — Full-stack commerce MVP

A Nepal-focused e-commerce starter for calisthenics equipment. Stack: React + TypeScript + Vite, FastAPI, SQLAlchemy, PostgreSQL, Alembic and Docker Compose.

## What is included
- [Customer accounts and inventory](docs/ACCOUNTS_INVENTORY.md) at `/account` and `/admin` → Inventory.
- [Guest cart and customer checkout](docs/CHECKOUT.md). Choose guest checkout or sign in. Existing installations require revision `0010_guest_events`.
- [Order operations and COD](docs/OPERATIONS.md) in **Admin → Operations**.
- Responsive storefront with category/search filtering and product detail.
- [Catalogue dashboard](docs/CATALOGUE.md#using-the-dashboard) at `/admin` with drafts, primary photo uploads and publication controls.
- FastAPI endpoints for products, categories, registration/login, orders and admin operations.
- JWT authentication with customer/admin roles and password hashing.
- Stock-aware order creation in a database transaction.
- Admin product and order management.
- PostgreSQL schema and Alembic migration.
- Pytest backend tests and GitHub Actions CI.
- Payment-provider adapter boundary for eSewa/Khalti. Live payment is intentionally disabled until merchant credentials and current provider specifications are configured.

## Run locally (Docker)
1. Install Docker Desktop.
2. Copy `.env.example` to `.env`. Replace all placeholders, including a unique random `SECRET_KEY` (generate 32 random bytes and encode as 64 hex characters).
3. For a new empty database only, verify the target and follow the sequence below.
   Existing installations must first follow [the recovery and upgrade procedure](docs/OPERATIONS.md#database-and-docker).
   ```bash
   docker compose up -d db
   docker compose build backend frontend
   docker compose run --rm --no-deps backend alembic upgrade head
   docker compose up -d backend frontend
   ```
4. Open the storefront at http://localhost:5173 or the dashboard at http://localhost:5173/admin after provisioning. For local photo testing set `APP_ENV=development` and `MEDIA_STORAGE=local`. Compose mounts backend/.okhreni-media for default local storage. Back up container-only photos before recreating older installations. To refresh only Vite without starting the backend or migrations, run `docker compose up -d --no-deps --build frontend`.
5. API docs: http://localhost:8000/docs
6. After verifying the target development database, initialize categories and provision an admin interactively:
   ```bash
   docker compose exec backend python -m app.seed_categories
   docker compose exec backend python -m app.provision_admin
   ```
   The optional demo seed requires development mode, explicit confirmation and a separate loopback demo database. See [operator restrictions](docs/CATALOGUE.md#operator-access). Existing administrators require explicit rotation as described in the catalogue guide.

## Run without Docker
Backend (Python 3.11+):
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# Configure DATABASE_URL and SECRET_KEY securely for this environment first.
alembic upgrade head
python -m app.seed_categories
python -m app.provision_admin
uvicorn app.main:app --reload --no-proxy-headers --no-access-log
```
Frontend:
```bash
cd frontend
npm ci
npm run dev
```
Set `VITE_API_URL=http://localhost:8000/api` in `frontend/.env`. See [photo storage](docs/CATALOGUE.md#product-photographs) before uploading anything.

## Important production checklist
This is a locally runnable MVP, not a production launch. Before public launch:
- Replace all secrets; use managed secret storage and HTTPS.
- Configure allowed CORS origins and a production database.
- Confirm business registration and merchant onboarding.
- Implement and test current eSewa/Khalti server-side verification using merchant credentials and official current API docs. Do not mark orders paid from a browser redirect alone.
- Add email/SMS notifications, rate limiting, backups, observability, privacy/terms, refund and delivery policies.
- Review security, accessibility, tax and consumer requirements.
- Deploy to a secured production environment. No AWS deployment is included.

## Payment safety
Checkout records unpaid orders pending confirmation. Delivery charges are pending and the displayed subtotal excludes them. Cash on Delivery is selected. Only an authorised administrator can verify a matching courier report. eSewa and Khalti are disabled. A future provider callback must verify the transaction server-to-server, validate amount/currency/order reference, and update the order atomically with an idempotency key.

## Roles
- `customer`: manage profile and addresses, shop, reserve at checkout, submit an unpaid order and view own orders.
- `admin`: manage products and inventory, manage orders, delivery, requests, verified COD collections and manual refunds.

## Project structure
```text
okhreni/
├── backend/
│   ├── app/
│   │   ├── api/       # API routes
│   │   ├── core/      # settings, security
│   │   ├── db/        # session and base
│   │   ├── models/    # SQLAlchemy models
│   │   ├── schemas/   # Pydantic schemas
│   │   ├── services/  # order/payment logic
│   │   ├── main.py
│   │   └── seed.py
│   ├── alembic/
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   └── src/
├── docker-compose.yml
└── .github/workflows/ci.yml
```
