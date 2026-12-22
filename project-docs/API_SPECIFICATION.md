# API Specification — Initial Contract

## Required extensions to the initial contract

Review the following operations against [R2–R11](REQUIREMENTS.md) before freezing OpenAPI. Route names and payloads remain technical design work.

- Account profile, saved items and owned order history. Include authenticated logout and reservation resumption.
- Reservation availability, creation, Yes extension, No release and authoritative expiry. Return remaining time based on the server.
- Manual delivery confirmation, cancellation requests and decisions, returns and replacements.
- Recorded early-dispatch approval and actual dispatch. Apply identical guards to generic status changes.
- Authorised customer, payment, role and audit access. Reject unavailable payment methods before order mutation.

The original candidate account endpoints now support a required password account capability. Require authenticated registered customers for private pilot checkout. Review the current unversioned API against the versioned target.

## 1. Conventions

- Base path: `/api/v1`
- Transport: HTTPS in deployed environments.
- Content type: `application/json` unless uploading files.
- Use consistent response schemas and meaningful HTTP status codes.
- Validate all input with Pydantic.
- Do not expose database internals or stack traces.
- Authentication and authorisation are enforced server-side.
- This is an initial endpoint inventory; exact request/response schemas must be implemented and documented in OpenAPI.

## 2. Public catalogue

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/products` | List published products with search/filter/pagination |
| GET | `/products/{product_id}` | Get one published product |
| GET | `/categories` | List active categories |

## 3. Customer and checkout

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/orders` | Validate and create an order |
| GET | `/orders/{public_order_number}` | Secure order lookup; requires a secure verification mechanism |
| POST | `/orders/{public_order_number}/cancellation-requests` | Request cancellation where policy permits |
| POST | `/payments/{payment_id}/initiate` | Initiate an approved payment flow |
| GET | `/payments/{payment_id}` | Retrieve safe payment status for the authorised order owner |

Outside the pilot, any future guest order lookup must use an unguessable reference plus a separate verification mechanism (for example, OTP or a secure signed link). Do not make order details public by sequential ID.

## 4. Authentication

Password login is required for the pilot. Candidate endpoints for technical review follow.
- `POST /auth/register`
- `POST /auth/login`
- `POST /auth/logout`
- `POST /auth/refresh`
- `GET /auth/me`

Use secure session or token handling appropriate to the deployment. Do not store long-lived credentials in browser local storage without a documented threat assessment.

## 5. Admin endpoints

All `/admin` endpoints require backend-enforced admin permissions.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/admin/dashboard` | Operational summary |
| GET/POST | `/admin/products` | List/create products |
| GET/PATCH | `/admin/products/{product_id}` | Read/update product |
| POST | `/admin/products/{product_id}/archive` | Archive product |
| GET | `/admin/categories` | List categories |
| POST | `/admin/categories` | Create category |
| GET | `/admin/inventory` | View stock |
| POST | `/admin/inventory/adjustments` | Adjust stock with reason |
| GET | `/admin/orders` | Search/filter orders |
| GET | `/admin/orders/{order_id}` | View order details |
| POST | `/admin/orders/{order_id}/status` | Validated status transition |
| POST | `/admin/orders/{order_id}/dispatch` | Dispatch only when eligible |
| GET | `/admin/payments` | View payment records |
| GET | `/admin/reports/sales` | Sales report |

## 6. Payment provider callbacks

Provider-specific callback/webhook routes must follow the provider's current official documentation. They must:
- Verify signatures/tokens or perform server-to-server verification as required.
- Validate amount, currency, order reference, and provider transaction identity.
- Be idempotent.
- Reject replayed or mismatched events safely.
- Avoid logging secrets or full sensitive payloads.
- Never trust a browser redirect as proof of payment.

Exact eSewa and Khalti callback contracts are TBD until merchant onboarding and current provider documentation are available.

## 7. Status codes

Use conventional status codes:
- `200` successful read/update.
- `201` resource created.
- `204` successful operation with no response body, where appropriate.
- `400` malformed or invalid request.
- `401` unauthenticated.
- `403` authenticated but not authorised.
- `404` resource not found or not visible to caller.
- `409` conflict such as insufficient stock or invalid state transition.
- `422` schema/semantic validation error where appropriate.
- `429` rate limit.
- `500` unexpected server error with safe external message.

## 8. API quality requirements

- Add pagination to list endpoints.
- Define stable error response shape.
- Document authentication requirements per endpoint.
- Define request and response schemas.
- Add integration tests for permissions and business rules.
- Use OpenAPI as a reviewable contract.
