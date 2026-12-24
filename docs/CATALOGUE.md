# Catalogue API and operator guide

## Deployment boundary and upgrade

[Inventory and accounts](ACCOUNTS_INVENTORY.md) describes revision 0005.
Stock remains read-only in product forms. Use the separate Inventory area
for approved adjustments.

Run commands from `backend/` with the locked backend dependencies. Verify the target
PostgreSQL database, take a backup and coordinate the API cutover before any authorised
upgrade. Stop older workers first. They do not enforce grants or the archive constraint
in their login flow. Run `alembic upgrade head` after checking the database
identity and `alembic current`. Revision 0002 adds administration and archive
state after 0001. Revision `0003_product_revision` adds a non-null integer
revision with constant server default 1, without any product UPDATE. PostgreSQL
still needs a table lock. Revision `0004_admin_revocation` adds database
triggers for account changes and new grants. Application hooks alone cannot
cover bulk or direct SQL updates. PostgreSQL needs permission to create
functions and triggers. Account writers need to be able to clear session
digests. If that update fails, the state change also fails.
Reserve a maintenance window and drain writers first.
URL-encode reserved characters in the database URL once. Alembic passes a
parsed SQLAlchemy URL directly to the engine. Never log the URL. No startup seed or automatic admin registration is required.

- Existing active flags are retained. Invalid public records are hidden. Existing inactive products remain hidden
  as drafts. Historical data cannot distinguish an earlier archive from an inactive
  draft. Review these records before publishing. No price, stock, ID, image or
  category assignment is backfilled. Existing provisional content remains provisional.
- `products.archived_at` is nullable. A database check disallows active archived rows.
  `is_active` remains the published flag so existing consumers retain their visibility rule.
- `catalogue_events` records actor, product, operation and database timestamp in the
  product write transaction. This provides an action history, not full field snapshots.
  PostgreSQL row locks serialize edits. Unique slugs include archived rows.
- `admin_access` grants access to an existing admin user and stores a nullable session
  digest. `login_buckets` stores pseudonymous counters. No old account is granted access
  automatically. Old admin JWTs stop working. Changes affect **all** existing routes
  using the shared admin dependency, including legacy order administration.
- Revisions 0002 through 0010 are forward-only. Downgrade refuses to discard audit records, grants or
  archive information. Use a reviewed forward fix or coordinated restoration from
  backup. Running an older application over these tables would bypass access checks.

The [canonical category procedure](ARCHITECTURE.md#canonical-catalogue-categories)
is separate. The demo product seed is development-only and no longer creates an admin.

### Recovery checklist

Before upgrading, capture an access-controlled database backup with roles and
grants available for recovery. Restore it to an isolated target and verify
the starting revision, row counts, product IDs, prices, stock and category links.
Keep writes paused until `alembic current` reports 0010_guest_events and
public visibility, revision values and protected route checks succeed. If the
upgrade fails, keep old and new workers stopped, check the actual revision and
transaction outcome and review a forward fix. If restoration is necessary,
restore into a clean target, repeat the checks and coordinate a compatible
application cutover. Reconcile any intervening writes before resuming traffic.
Do not stamp over a failure or drop grants, audit history or revisions.

## Operator access

`APP_ENV` accepts production (default), development or test. Production refuses
a missing key. Only explicitly selected development and test modes generate a
temporary key when omitted. Use this fallback only for a single process. Each
restart invalidates tokens and changes the throttle identifiers.

The optional `python -m app.seed --confirm-demo` requires `APP_ENV=development`,
a PostgreSQL psycopg URL with a dedicated password at 127.0.0.1 without query
overrides and both database and role named `okhreni_demo`. The shared test
and demo transport guard rejects [libpq overrides](ARCHITECTURE.md#postgresql-checks-in-ci)
and pins the driver address. Before inserting, the command checks the database,
role, loopback client and server addresses and server port against the configured
port (5432 if omitted). Reserve those names exclusively for disposable local demos,
never use port forwarding and never point this command at deployed data.
It inserts missing demo slugs directly, outside normal publication and audit
rules. Existing rows are preserved. It is unnecessary for ordinary setup.


Supply a unique high-entropy backend-only `SECRET_KEY` through a secret manager or
local untracked environment. Generate 32 or more random bytes in a trusted
secret manager, encoded as 64 hex characters or at least 43 base64url characters.
Every worker must use the same value. The validator rejects short, repetitive,
low-diversity and common placeholder values. Validation cannot prove randomness.
Coordinated key rotation invalidates existing JWTs and changes throttle keys.
Configure explicit trusted browser origins in `CORS_ORIGINS`.
Keep keys out of Vite variables. Admin inactivity expiry is fixed at 10 minutes.
Serve over HTTPS. The API uses the ASGI peer address and ignores raw forwarded
headers. Start Uvicorn with `--no-proxy-headers` for direct traffic, or set
`FORWARDED_ALLOW_IPS` to the empty string in its process environment. Uvicorn
can otherwise trust loopback by default. Only enable proxy headers with an
explicit allowlist of controlled proxy addresses and a proxy that strips and
replaces client-supplied headers. Never use a wildcard. Enforce this at the
server before it rewrites the ASGI peer.

Use a trusted interactive terminal with access to the intended PostgreSQL database.

```sh
python -m app.provision_admin
# Existing active admin only, including a previously seeded account
python -m app.provision_admin --rotate
```

Enter a valid email and a new unique password twice. No password arguments, environment
admin passwords or default admin credentials are used. Creation refuses existing
addresses. Rotation never promotes a customer and revokes the previous admin session.
Legacy addresses that fail email validation require a new valid admin address and
a separately reviewed account cleanup. Treat database/CLI access as privileged.
Passwords use existing salted bcrypt, with an admin minimum of 15 characters and a
maximum of 72 UTF-8 bytes to avoid truncation.

### Account state changes

Changing an account’s active flag or role clears its administrator token digest
in the same transaction, including SQL updates outside the application. Deleting
a grant removes its session. New grants start without a digest even if an old
value is supplied. Require a new login after restoration. A signed session-type
claim prevents an administrator token being reused as a customer token after
demotion. Existing administrator tokens without that claim require a new login.
Never restore session digests or disable the triggers during routine account work.

## Using the dashboard

After [provisioning](#operator-access), open `/admin` on the storefront origin
and sign in with the provisioned email and password. Reloading restores a valid session without extending it. Sign out to revoke it on the server. Expiry clears the
editor, including unsaved work. Revocation is detected on the next request.

Search by product name, filter by category or status and page through results.
Select **New product** or open an existing row. Enter the approved product name,
unique lowercase hyphenated slug and positive whole NPR price. Choose a primary
photo to upload and preview it. Save the draft, then review the server's
publication issues. Complete the description and canonical category and save
again before choosing **Publish**. Verify the result in the storefront.
Saving edits to a published product changes its public content immediately.
Use **Unpublish** first to stage revisions. **Archive** permanently locks the
record. Stock is read-only and new drafts start at zero.

For conflicts, copy any unsaved changes before discarding and reloading.
Reconcile against the new revision. After an interrupted write, inspect the
saved record before retrying.

## Product photographs

Use only owner-approved, properly licensed photographs intended for public
distribution. Choosing a photo sends the raw bytes to `POST /api/admin/media`
with the admin cookie and session header and `image/jpeg`, `image/png` or `image/webp`
as Content-Type. No multipart wrapper or filename is required. Maximum input
and processed size is 5 MiB. Single frame only, up to 16 million pixels.
The API decodes, applies orientation and encodes fresh WebP pixels without
source metadata. A 201 response contains `image_url` under `/media/`.
Unsupported types return 415, invalid images 422 and oversized bodies 413.

The preview uses public `GET /media/{name}` with a random 32-hex WebP filename.
Anyone with the URL can see the image even before publication or after archive.
Only saving the product assigns the image. Failed or abandoned edits can leave
unreferenced files. Removal detaches the reference without deleting shared
objects. Retain originals separately and check all references before any
manual cleanup. Route older approved media paths separately if needed.

- **Local** — Set backend `APP_ENV=development` or `test` and
  `MEDIA_STORAGE=local`. Use a private writable `MEDIA_DIRECTORY` outside
  public assets (default `.okhreni-media` relative to the backend process).
  The Vite dev and preview servers forward `/media/` to
  `MEDIA_PROXY_TARGET` (default `http://localhost:8000`, Compose uses the
  backend service). Container storage is disposable. Use the host workflow
  with persistent storage for local onboarding.
- **Production** — Set `MEDIA_STORAGE=s3`, `MEDIA_BUCKET`, `MEDIA_REGION`
  and optionally `MEDIA_ENDPOINT` for a compatible HTTPS endpoint.
  Supply a workload role or the backend SDK's credential chain, never frontend
  variables. Require a private bucket, SigV4, conditional writes and scoped
  GetObject and PutObject access under `products/`. Media operations return
  503 when production storage is missing or unavailable. Other catalogue
  operations remain available. Test upload and readback in staging before use.
  Confirm provider costs, retention, backups and restoration before deployment.
- **Routing** — Build with `VITE_API_URL=/api` behind HTTPS, serve the SPA
  for `/admin` and forward `/api/` and generated `/media/` URLs to FastAPI
  before the SPA fallback. Apply request size, timeout and rate limits at
  the edge. Do not log authorization headers or request bodies.

## Dashboard authentication

1. Submit JSON email and password to `POST /api/auth/login?audience=admin`.
   Include credentials and the `X-Admin-Session: 1` header on all dashboard calls.
   The browser receives a host-only HttpOnly SameSite=Strict cookie scoped to
   `/api`, Secure in production. Keep UI and API on the same site, allow only
   trusted explicit origins and use HTTPS. The response gives remaining seconds.
2. GET `/api/auth/admin-session` checks the deadline. POST to the same path
   on trusted user interaction renews a valid signed token for 600 seconds.
   The session identifier stays fixed across renewals. The grant stores its
   digest. Every privileged request checks signature, expiry, identity and grant.
   A fresh login replaces the prior grant. Legacy bearer clients must log in
   again after 10 minutes. Existing admin sessions require a fresh login on upgrade.
3. POST `/api/auth/logout` revokes the grant and clears the cookie. Already
   executing requests may finish. A failed logout requires retrying.

Admin and auth responses use no-store. The required custom header and explicit
origin checks protect cookie requests from cross-site forms. Injected scripts
could still act as the user. Use a strict CSP and redact credentials at proxies.
Shared login reserves capacity before bcrypt
using atomic counters in fixed one-minute windows. Each IP has 30 slots and
each normalized email has eight. Success refunds both in the transaction that
issues the session. Failures and interrupted attempts retain their slots until
the boundary. An email rejection still charges the IP. An exhausted IP cannot
charge another email. HTTP 429 includes seconds until the next boundary.
Rejected requests never extend the window. A sustained attack can exhaust
successive windows, shared networks may see limits and bursts can straddle
boundaries. Synchronize worker clocks and apply edge abuse and request-size
limits. Password verification releases the database connection first. A fresh
locked identity and grant check precedes token issuance.
MFA, account recovery, granular roles and durable security
event retention remain separate decisions.

## HTTP catalogue contract

All paths below start with `/api`. Product lists return JSON arrays. Optional
`q` uses case-insensitive name matching with SQL LIKE wildcards. `category` matches
a slug. `offset` defaults to zero and `limit` accepts 1–100. Admin lists default
to 50. Public requests without a limit keep returning the full list for the current
storefront. Newest first, then descending ID. Pagination does not return totals.

| Method and path | Result |
| --- | --- |
| GET /categories | All categories, including legacy rows |
| GET /products | Published, non-archived items only |
| GET /products/{id} | Published item or 404 |
| GET /admin/products | All states, optional status=draft, published or archived |
| GET /admin/products/{id} | Any state, including archived |
| POST /admin/products | Create a draft, 201 |
| PATCH /admin/products/{id} | Update supplied fields, 200 |
| PUT /admin/products/{id} | Compatibility edit requiring name, slug and price. Omitted optional fields preserved |
| POST /admin/products/{id}/publish | Validate and publish, 200 |
| POST /admin/products/{id}/unpublish | Return to draft, 200 |
| POST /admin/products/{id}/archive | Hide and permanently lock editing, 200 |
| DELETE /admin/products/{id} | Same soft archive. Repeated calls are safe |

Public fields remain id, name, slug, description, price_npr, stock, category_id,
image_url and is_active. Admin product responses add created_at, archived_at,
revision and `publication_issues`, a list of stored field names requiring attention.

### Legacy record recovery

Public lists omit records that fail public field validation before applying
offset and limit. A valid detail ID returns 404 for missing, invalid, inactive
or archived records. Exclusion leaves database values and active flags untouched.
Legacy products with empty descriptions or legacy/absent category links can
still be read when otherwise valid. A new publication requires a description
and a canonical category. Only approved /media/ paths or null are eligible for
public image references. Old external references can therefore hide a product.

The admin API returns PostgreSQL infinities and dates outside Python's datetime
range as strings and flags the affected timestamp in `publication_issues`.
Products with such creation dates stay hidden. Unpublishing or archiving
preserves the original creation timestamp.

Order creation locks product rows in ID order and checks the same public
eligibility rules before writing anything. [Checkout](CHECKOUT.md) requires an active
reservation. Cart additions for hidden products return 404. Stock or publication
changes at checkout return 409 and leave stock unchanged. Public product stock
now reports available units after reservations. The inventory dashboard lists
both physical and available units.

Inspect the raw values and issue list through the protected API. Treat historical
text as untrusted and never render a raw image field as a URL. Unpublish first
for staged corrections, then explicitly edit and republish. Archive directly
when the record should remain locked. Both recovery operations accept invalid
product fields. Neither changes the original price, stock or category. Negative
stock requires a separate authorized inventory correction. Catalogue edits cannot
supply stock. Public filtering may scan more rows than the requested page size.

Names must contain visible content. A BOM, a name consisting solely of whitespace,
formatting or blank fillers, or an otherwise invalid stored name blocks publication.
New writes trim surrounding whitespace. Joiners and combining marks within real
text are preserved, including Nepali text. Both test suites use the vectors in
`frontend/product-names.json`.

### Revision checks
Every edit, publish, unpublish, archive and DELETE requires the query parameter
`expected_revision` from the last administrator read, for example
`PATCH /api/admin/products/7?expected_revision=1`. Missing or invalid values
return 422. The service locks the row and rejects stale revisions with 409.
Refetch and let the administrator reconcile the changes before retrying.
Successful changes advance revision once together with the audit event.
Identical edits and redundant transitions with the current revision leave
both unchanged. Archive returns a message, so refetch to see the new revision.
The revision covers catalogue writes only. Inventory remains a separate concern.
Admin reads and writes require the server-side grant.

Create requires trimmed name (2–160), lowercase hyphenated slug (2–180) and
positive integer price_npr (whole NPR, up to 2147483647). Optional description
(up to 10000 characters), category_id and image_url can follow. Supply the
database category ID resolved from the canonical slug. The exact canonical name
and slug must match. Clear category or image with null on a draft. Publication
requires a nonblank description and canonical category. Published edits must keep
the product valid. Publication refuses legacy fields that would change during normalization. Explicitly edit those fields. Unpublish a legacy item first if it needs staged corrections.

**Admin compatibility change:** write bodies reject stock, is_active, timestamps,
IDs and other undeclared fields. Use the lifecycle endpoints. New items have zero
stock. Existing stock is untouched, including on PUT. Zero-stock published products
remain visible as unavailable. Inventory management remains separate.
Only optional root-relative /media/ paths with simple ASCII filenames and lowercase
jpg, jpeg, png, webp or avif extensions are accepted. The API never fetches URLs.
A product write validates the path only. It cannot verify rights or asset existence. The owner must approve actual
products, prices, imagery and any claims before publication. No requirements for
variants, ratings, mandatory photos or minimum stock were inferred.

Expect 401 for missing/invalid authentication, 403 for non-admins, 404 for absent
items, 409 for duplicate slugs or locked records and 422 for invalid inputs.
After a revision conflict the dashboard offers an explicit reload.

## Verification

Use the [isolated catalogue fixture instructions](ARCHITECTURE.md#catalogue-contract-and-local-checks).
Set `APP_ENV=test` for local checks. Run `python -m pytest -q -k 'not postgres'` for the local in-memory suite or
`python -m pytest -q` with the dedicated test service. The migration compatibility
test inserts synthetic rows at revision 0001 before upgrading in the same isolated
transaction. No real database, seed command or operator credentials are required.

From `frontend/`, run `node --experimental-strip-types --test catalog.test.mjs`
and `npm run build`. Set `CHROME_BIN` to a local Chrome executable and run
`node --test admin.test.mjs storefront.test.mjs` to exercise both production
bundles with simulated API responses. Browser tests skip without that variable.
The backend tests use temporary local storage and a mocked S3 client.

## Local Task 05 rehearsal

The local development database has a one-time owner-authorized batch of 15
published examples and one archived lifecycle check. These are not supplier
records. All 15 remain illustrative. The database, API and admin dashboard
retain the `demo05-` slugs, `(Demo)` name suffixes and provisional descriptions.
The customer storefront removes the Demo labels for display only. Product
details still explain that the photo, price and stock are illustrative and
the item is not for sale. See [photo sources](PHOTOGRAPHY.md#local-task-05-rehearsal-catalogue).
Do not deploy this database or use it for real orders.

The import ran through the catalogue and media services under the sole active
administrator grant. It required development mode, the expected PostgreSQL
database and schema version, the six canonical categories and an empty product
table under a write lock. Repeating the batch with the same slug set is a no-op.
Other nonempty catalogues fail closed. Only the newly created zero-stock drafts
received provisional quantities, recorded as demo_stock events. These historical events predate the separate movement ledger. The extra check record was published,
unpublished and archived inside one transaction, never publicly visible.

To retire the examples, find each (Demo) product in /admin, verify its slug,
unpublish and archive it. Keep the archived rehearsal row and history. Create
new drafts for genuine items with owner-approved photos and prices. Do not
reuse provisional quantities or delete shared images. Real stock needs a
separate approved process.

Keep the local signing key in the ignored root environment file. Ordinary
restarts retain it. Development Compose mounts the ignored host directory
`backend/.okhreni-media/` at the backend's default local media path. Preserve
any container-only uploads before switching to the mount. An existing container
keeps its old storage until recreated. Never overwrite newer images.
