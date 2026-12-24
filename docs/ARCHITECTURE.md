# Architecture

## Public storefront

`frontend/src/main.tsx` loads the storefront except at `/admin` and `/account` (optional trailing slash). It reads the public FastAPI products, categories and individual product endpoints without a bearer token. Category links use the six R3 slugs. Unmapped records remain in All equipment. Image URLs resolve against the storefront and must share its origin.

The legacy `App.tsx` and its stylesheet are retained as inactive source. Legacy account, cart, checkout, payment and legacy admin interfaces have no public route in this build. Reconnecting them requires separate approval. This UI boundary does not change backend route access or replace server-side authorization.

## Customer accounts and inventory

[Task 06 operations and API](ACCOUNTS_INVENTORY.md) covers revision 0005,
session boundaries, stock transactions and browser testing. The new account
entry and catalogue dashboard share HTTP helpers with separate credentials. The server
uses the original users, auth routes, login buckets and order ownership.
Customer writes serialize on the authenticated owner. Inventory writes
serialize on product rows and record a movement in the same transaction.
Catalogue revisions remain independent of stock.

## Catalogue administration

See [Catalogue API and operator guide](CATALOGUE.md) for migrations 0002 through 0004,
admin provisioning, login throttling, session revocation and product state changes.
The separate React entry at `/admin` uses a renewable HttpOnly cookie. It uses the
existing FastAPI routes and catalogue services. The upload endpoint returns a
same-origin path for the existing product image field. Assigning or clearing
that field uses the same revision and audit transaction as other edits.
The [media adapter](CATALOGUE.md#product-photographs) stores immutable WebP files
locally in development or in private S3-compatible storage. No schema change is required.

## Shopping cart and checkout

[Checkout API and transaction guide](CHECKOUT.md) describes revisions 0006 and 0007,
the cart and reservation tables and the replacement for direct order submission.
The storefront stores guest product IDs, quantities and a merge UUID locally.
Sign-in and registration import the cart with a durable receipt in the same
transaction as the authenticated cart changes. The active React account page owns the session and loads shopping in the same
tab. Only the backend prices items. A cart edit does not take physical stock.
A checkout holds units until expiry, release or conversion. Confirmation
commits the order, its snapshot items, the source reservation, inventory
movements and cart cleanup together.

## Guest checkout

Revision 0009 permits either a user foreign key or a guest identity on an
order and either a user or a private capability digest on a reservation.
Revision 0010 permits guest-attributed events without a user ID. Guest checkout uses the same product locks, held lines, expiry predicate,
server totals and transaction for stock movements and order creation.
The reservation lock serializes guest confirmation and release. A separate
HMAC binds the reviewed delivery fields to the hold. Anonymous holds have no
account cart, login grace or automatic extension. No guest profile or saved
address is created. See [guest API](CHECKOUT.md#guest-checkout-and-api).

## Order operations

[Operations](OPERATIONS.md) covers revision 0008, the dispatch gate, cancellation,
returns, COD and manual refunds. The server locks the actor and grant for admin
writes, then the order. A stock reversal locks affected products in ascending
ID order. An order revision and the associated event commit together. The
previous arbitrary status update endpoint was removed. There is one order
throughout fulfilment. History and live orders are queries over that row.

## Trust boundaries
- Browser input is untrusted.
- JWT identifies the user; admin endpoints check role server-side.
- Product price, stock and totals are calculated on the backend.
- Payment success must never be inferred from a client redirect.

## Canonical catalogue categories

The storefront resolves each slug to the actual database ID. IDs can differ across environments.

| Name | Slug |
| --- | --- |
| Pull-up Equipment | `pull-up-equipment` |
| Parallettes | `parallettes` |
| Dip Equipment | `dip-equipment` |
| Resistance Training | `resistance-training` |
| Gymnastics Equipment | `gymnastics-equipment` |
| Accessories | `accessories` |

An authorised developer can initialize an already migrated PostgreSQL database.
Verify the target `DATABASE_URL` first. From `backend/` with the backend environment active, run

```sh
python -m app.seed_categories
```

This explicit command inserts only missing pairs in one transaction. A conflicting
name or slug aborts the operation. Review the reported row and its product links
before retrying. The legacy Training Equipment (`training-equipment`) row stays
intact because existing products may reference it. Product classification requires
owner approval. Empty groups are expected until products are assigned.
Both the service and initializer import canonical definitions from `app.taxonomy`.
The separate demo command requires explicit confirmation on a dedicated local
development database. See [operator restrictions](CATALOGUE.md#operator-access).

### Catalogue contract and local checks

The API lists categories by name and active products newest first. Products with
equal creation timestamps use descending product ID as the tie breaker. The optional `q` filter
matches product names using SQL ILIKE. The storefront also searches descriptions
locally. A category filter uses the exact slug. Empty and unknown categories
both return HTTP 200 with an empty list. Active uncategorised products remain
in the unfiltered list when they meet the public response contract. Invalid
records are filtered before pagination. Missing, invalid, unpublished and
archived products return HTTP 404 for a well-formed public detail request.
The admin view preserves stored values and reports publication issues.

From `backend/`, run `APP_ENV=test python -m pytest -q -k 'not postgres'` for the health
check, connection guards and in-memory SQLite contract cases. These tests
apply the existing Alembic migration to a fresh in-memory database. They
require neither a running database nor the category initialization command.

### PostgreSQL checks in CI

The backend job runs `pytest -q` against a disposable PostgreSQL 16 service.
Before CI runs, a repository administrator must provision the Actions secret
`CI_POSTGRES_PASSWORD` with a unique, non-production, single-line test password.
GitHub passes it to the service as `POSTGRES_PASSWORD` and to pytest as
`TEST_DATABASE_PASSWORD`. The job generates a separate ephemeral application
signing key. Runs without access to the secret (including untrusted fork PRs)
cannot start the service. Never use production credentials or grant untrusted
code access to secrets.

For an authorised local full run, use a fresh disposable service only. Supply
the following through a trusted process launcher or secret manager to
both the service and the test process as appropriate. Keep secrets out of
tracked files, command arguments, logs and shell history.

- Configure the service role `okhreni_test` and database `okhreni_catalog_test`.
  Give the role schema creation rights in that database.
- Set `TEST_DATABASE_USER` to that role. Supply the same raw password to the
  service and test process using the variables above. Do not percent-encode it.
- Set `TEST_DATABASE_URL` to the credential-free endpoint
  `postgresql+psycopg://127.0.0.1:<mapped-port>/okhreni_catalog_test`.
  Use the assigned loopback port in 1–65535 excluding 5432. Query parameters
  and embedded credentials are rejected. SQLAlchemy constructs its connection
  URL from separate fields at runtime.
- Run `python -m pytest -q` from `backend/`. The application `DATABASE_URL` is
  never a fallback and its database name must differ from the test name.

Psycopg can resolve the network address independently of the URL host. Before
engine creation the fixture rejects nonempty PGHOST, PGHOSTADDR, PGPORT,
PGSERVICE, PGSERVICEFILE, PGSYSCONFDIR, PGDATABASE, PGUSER, PGOPTIONS, PGPASSWORD and PGPASSFILE.
It explicitly pins libpq hostaddr to 127.0.0.1 and checks the connected database
and role before creating anything. Run only on a trusted runner where the
mapped port belongs to the disposable service. Loopback and matching names
cannot establish that a port is free of forwarding or that a database is disposable.

Each sequential PostgreSQL case creates a unique schema in a fixture-owned transaction.
Alembic uses that connection. The tests check the active schema, migrated
tables, version record and transaction identity. FastAPI uses a session with
savepoints. Teardown rolls back the outer transaction and checks that the
schema and migrated tables are absent. This depends on transactional migrations
that respect the search path. Review any future autocommit or explicitly
schema-qualified operations before including them in this test setup.

The concurrency suite uses the same guarded endpoint and identity checks, then
commits its own random schema. Each worker transaction selects that schema
locally, checks its OID and database identity and applies lock and statement
timeouts. Barrier tests check distinct backend process IDs. Cleanup verifies
the identity again before dropping just that schema and checks its absence.
Only use a disposable cluster. An interrupted test process can leave a schema
behind until the entire temporary service is discarded. The full suite runs
under the existing CI job. Local runs need `APP_ENV=test` or a valid signing key.
