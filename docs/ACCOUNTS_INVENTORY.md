# Customer accounts and inventory

## Upgrade and recovery

The API and both dashboards require `0010_guest_events` (after `0009_guest_checkout`). For an existing
installation follow the [backup and recovery checklist](CATALOGUE.md#recovery-checklist).
Preserve container-local media separately before any container recreation.
Compose checks the database revision at startup and refuses a mismatch. Do not start
it against an unverified target. Pause writers, verify the database identity,
back up and test a restore. Compare the following read-only result before and
after migration. Use the same PostgreSQL client time zone and date settings.

```sql
SELECT count(*), count(*) FILTER (WHERE is_active),
       count(*) FILTER (WHERE archived_at IS NOT NULL),
       md5(string_agg((to_jsonb(p) - 'low_stock_threshold')::text, ',' ORDER BY id))
FROM products p;
```

From backend with the approved environment run `alembic current`, then
`alembic upgrade head` and `alembic current`. Check the new head, dashboard,
address and history permissions before resuming traffic. No product seed,
account reassignment or opening movements are needed. DDL requires table
locks and permission to create indexes, a function and a trigger. Migration
is forward-only. Coordinate a forward repair or restore a verified backup
to a separate target with compatible application code and reconciliation.
Never roll back by dropping the ledger or revocation state.

## Identity and accounts

Open `/account` from the storefront. Registration signs the customer in.
Enter the password twice in the browser. The profile shows the registered
email and lets the owner change their name. Saved addresses carry individual
recipient phone numbers. Email changes, verification and password reset are
unavailable. Order history displays genuine records or an empty state.

All paths below include the API prefix. Submit JSON bodies. Protected routes
require the Authorization bearer header. See FastAPI `/docs` for response shapes.

| Method and path | Contract |
| --- | --- |
| POST /api/auth/register | full_name, email, password and optional phone. Returns 201, token and customer. Duplicate email returns 409. Extra registration keys are ignored for compatibility and cannot assign permissions. |
| POST /api/auth/login?audience=customer | email and password. The dashboard requests audience=admin. A mismatch returns the same 401 as bad credentials. Omitting audience preserves the legacy login API. |
| GET /api/customer/profile | Current customer only. Existing /api/auth/me still supports both roles. |
| PATCH /api/customer/profile | full_name only |
| POST /api/customer/password | current_password and new_password. Success returns 204 and revokes all customer sessions. |
| POST /api/customer/logout | 204, ends all sessions for this customer. /api/auth/logout remains admin-only. |
| GET, POST /api/customer/addresses | List own addresses, or create one with the fields below (201). |
| PUT, DELETE /api/customer/addresses/{id} | Replace the address fields, or remove the address (204). Unknown and other owners' IDs return 404. |
| PUT /api/customer/addresses/{id}/default | Select an owned address, no body. |
| GET /api/orders/mine | Customer only. Newest first with optional offset and limit (1–100). Omitting limit retains the old full list. Includes created_at, order_number, status, totals and snapshot items. |

Registration lowercases validated email, uses the existing unique users.email
constraint and catches racing inserts. The 409 reveals registration status.
New passwords require 15 characters minimum, at most 72 UTF-8 bytes, no NUL
and some non-whitespace. Existing salted bcrypt and shared per-IP and per-email
login buckets remain in use. Registration and password changes use separate
budgets (30 per peer, 8 per email per minute, counting successes too). Review
proxy trust before launch. Never log credentials or authorization headers.

Customer JWTs carry a version checked against users.session_version (default
zero) and the active customer role on every request. Logout increments it.
The database trigger advances it on password, role and active-state changes.
Unversioned customer tokens require a fresh login. Admin sessions retain their
grant and digest checks. Password verification and hashing run outside the
transaction, followed by a locked identity recheck before a password change.

Browser registration and customer login use `X-Customer-Session: 1` and
credentialed requests. The response gives remaining seconds and sets a
host-only HttpOnly `okhreni_customer` cookie scoped to `/api`, SameSite Strict
and Secure in production. API clients without the header retain bearer login.
GET `/api/auth/customer-session` validates the cookie on account load without
extending the fixed lifetime (default 60 minutes via ACCESS_TOKEN_EXPIRE_MINUTES).
Logout and password changes invalidate the session version and clear the cookie.
The [dashboard](CATALOGUE.md#dashboard-authentication) has its own cookie,
header and inactivity deadline. Requests selecting both cookie roles are rejected.
Use HTTPS, explicit trusted CORS origins and same-site frontend and API hosts.
Never log cookies or authorization headers. If logout fails, retry before leaving
a shared device.

customer_addresses references users.id. Send recipient, phone (8–10 digits,
optional 0 or +977 prefix), province, district, municipality, ward (integer
1–99), locality and optional instructions. These are format checks, not a
government address registry. The first address becomes default. Deleting
the default promotes the oldest remaining ID. An owner row lock serializes
changes and a partial unique index limits defaults to one per user. The
orders.user_id foreign key remains required for account orders. Guest orders have a null owner and a separate guest name. No guest backfill or contact
matching occurs. An owner/date/ID index and batched item loading support
history. Profile and address changes never rewrite order snapshots.

## Inventory operations

From Products choose Inventory. Filter by product name, category or stock
state. Open a row to review history, adjust stock or set the low threshold.
Product IDs identify items. Archived items are read-only. A new draft has
zero stock. The default threshold of 5 is an adjustable starting value.
At zero the state is out, positive stock up to and including the threshold
is low, and greater quantities are in stock. A zero threshold disables low
warnings. Negative legacy balances display as out and need correction.

| Method and path | Contract |
| --- | --- |
| GET /api/admin/inventory | q, category slug, status (in, low, out), offset and limit. Shows publication, current units, threshold and latest movement time. |
| POST /api/admin/inventory/{product_id}/adjustments | kind (increase, decrease, set), integer quantity and mandatory reason up to 500 characters. The dashboard sends expected_stock on every adjustment. Stale values return 409. The API requires it for set. After a timeout inspect history before retrying a relative adjustment. Returns the movement (201). |
| PUT /api/admin/inventory/{product_id}/threshold | low_stock_threshold, integer 0–2147483647. No quantity change or movement. |
| GET /api/admin/inventory/movements | Optional product_id and kind (including order), sort asc or desc by date then ID, offset and limit. |

Both lists default to 50 results and accept 1–100. All four operations require
an active administrator grant. Review the confirmation before submitting.
Increase and decrease apply positive deltas in the requested direction to
the latest locked balance, so the actual result may differ from the preview.
Set corrects to an absolute quantity. No-ops, non-integers, negative outcomes
and integer overflow fail validation. If a response is lost, inspect history
before retrying. A second accepted adjustment is a separate movement.

inventory_movements references products and either the acting user or the
originating order for a system debit. Checks enforce movement direction,
balance arithmetic and actor type. Date/ID and product/date/ID indexes support
history. Stock and exactly one movement per changed product commit together.
The [checkout service](CHECKOUT.md) records system debits on confirmation. The stock column is on hand. The available column subtracts unexpired holds. Corrections below reserved units return 409. History has
no edit or delete route. Correct mistakes with a new reasoned movement.
Restrict direct database writes and protect backups. The ledger is not
tamper-proof against database operators.

## Local verification

Use the existing [isolated PostgreSQL setup](ARCHITECTURE.md) and the backend
virtual environment for the complete pytest run. Without a disposable service
use only the SQLite subset. From backend run
`APP_ENV=test DATABASE_URL=sqlite:// python -m pytest -q -k 'not postgres'`.
From frontend run the following after installing locked dependencies.

```sh
npm run build
CHROME_BIN="/path/to/chromium" node --experimental-strip-types --test *.test.mjs
```

Use Node 22.6+ with strip-types support. The combined browser test uses
../backend/.venv/bin/python (override TEST_PYTHON), random test credentials,
a private browser profile, a temporary SQLite database and loopback FastAPI.
Without CHROME_BIN browser tests skip. The production SPA host must serve
index.html at /account and /admin. Configure VITE_API_URL and media routing.
The development database and media must never be used as browser fixtures.

Before pilot review account recovery, privacy, backups, access and abuse
controls. See [checkout limitations](CHECKOUT.md) for reservation timing,
order conversion and delivery charges. See [operations](OPERATIONS.md) for dispatch and COD. Deployment and notifications remain separate.
