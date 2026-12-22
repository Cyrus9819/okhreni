# Architecture

## Public storefront

`frontend/src/main.tsx` mounts `Storefront.tsx` exclusively. It reads the public FastAPI products, categories and individual product endpoints without a bearer token. Category links use the six R3 slugs. Unmapped records remain in All equipment. Image URLs resolve against the storefront and must share its origin.

The legacy `App.tsx` and its stylesheet are retained as inactive source. Account, cart, checkout, payment and admin interfaces have no public route in this build. Reconnecting them requires separate approval. This UI boundary does not change backend route access or replace server-side authorization.

## Implementation snapshot and target

The flow below describes existing source, without runtime verification. For the approved target see [requirements](../project-docs/REQUIREMENTS.md) and [architecture](../project-docs/ARCHITECTURE.md). Mandatory checkout login aligns with pilot scope. Fixed delivery fees and order-time deductions are implementation choices under review. Wallet orders can consume stock despite missing payment integrations. The current status update bypasses the required hold. Timed reservations, manual delivery confirmation, recorded exceptions, cancellation release and return requests remain implementation gaps.

The browser-based React application calls the FastAPI REST API. FastAPI validates request data with Pydantic, applies authentication/authorization dependencies, and delegates order creation to a service. SQLAlchemy persists records in PostgreSQL.

## Legacy order flow
1. Customer signs in and receives a short-lived JWT.
2. Customer submits product IDs, quantities, delivery details and payment method.
3. Backend reloads prices and stock from the database (never trusts browser prices).
4. Backend locks selected product rows, checks stock, computes totals and creates order/items in one transaction.
5. Stock is decremented only if the order transaction commits.
6. Online payment remains unpaid/pending until a future provider verification endpoint validates it server-to-server.

## Trust boundaries
- Browser input is untrusted.
- JWT identifies the user; admin endpoints check role server-side.
- Product price, stock and totals are calculated on the backend.
- Payment success must never be inferred from a client redirect.
