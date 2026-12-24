# Order operations and COD

Task 08 enables manual Cash on Delivery. eSewa and Khalti appear as disabled
**Coming Soon** choices. No gateway, automated refund, courier API or live
commercial launch is configured. Use disposable data for rehearsals.

## Daily workflow

1. Sign in at `/admin` and open **Operations**. Start with **Needs attention**
   for disputes, requests, failures, pending refunds, unpaid received orders
   and reported cash awaiting reconciliation. Check **Live orders** for new
   work. **History** includes completed and cancelled orders. **All orders**
   includes both. Search by order number, account name or phone and filter
   by fulfilment status, payment status and Nepal calendar date. **Customers** searches account name,
   email and phone. Open a customer to see their orders and delivery details.
2. Open an order. Check the address, recipient, quantities and purchase prices.
   Contact the customer to confirm serviceability, COD and the delivery fee.
   **Confirm delivery fee and prepare** records the agreed whole-NPR charge
   and evidence. Zero must be an explicit agreement. The server adds the fee
   to the order subtotal. If agreement is missing, leave the order placed.
   Record contact attempts with **Add internal note**. Do not store passwords,
   financial credentials or unnecessary personal information.
3. Wait until the displayed dispatch eligibility time. A separate **Approve
   early dispatch** action requires an administrator and reason. Approval
   never dispatches anything. A pending request blocks dispatch even after
   approval. Reload before handoff and coordinate with other operators.
   Only after actual handoff use **Record actual dispatch**, enter the courier,
   tracking or delivery reference and notes, and optionally contact and ETA.
   The server timestamps this event. Record attempts or failures with reasons.
4. A customer can confirm receipt in **Account → Order history**. Alternatively,
   verify with the courier or customer and use **Confirm delivery**, recording
   the source in the note. This moves the original order to history and does
   not confirm payment. An eventual successful delivery after a failed attempt
   may be confirmed until goods have been returned. Non-receipt reports remain
   open even after confirmation. Investigate, record evidence and explicitly
   resolve the dispute. Original confirmations stay in the timeline.
5. After a timeout or conflict, use **Reload order** and review the timeline
   before trying again. Never repeat a physical handoff or cash transfer just
   because a browser response was lost.

The summary is a snapshot of order counts, not revenue. Today uses Nepal time.
Dispatched orders also count as awaiting confirmation. Live includes unresolved
failed deliveries. Failed deliveries includes returned failures. Low stock
counts non-archived positive on-hand quantities at or below threshold.
Pending COD includes unpaid orders before dispatch, including quotes in progress.
Verified counts orders ever verified, even if refunded. Unreconciled includes
reports awaiting verification or gross remittance. Counts overlap.

## Guest orders and diagnosing missing pages

Find a guest by name, phone or order reference in **All orders**. Guest details
appear on the order itself. They never create a Customers directory entry.
Use the usual fee confirmation, dispatch, admin receipt and COD controls.
Do not disclose contact information or accept a public order number alone as
identity evidence. The [guest receipt](CHECKOUT.md#guest-checkout-and-api) allows private requests, receipt confirmation and disputes. For a support request first verify identity independently under an approved procedure. Choose **Record verified guest request**, enter the verification method and a minimal note. The timeline attributes this to the administrator and records the time. Review and decide separately. Never ask for the private code.

A 404 for summary and inventory with a working catalogue can mean an older
backend image. Verify the deployed routes, image and actual migration revision.
A protected route normally returns 401 without credentials. Check the current
grant for 403 and service health or schema compatibility for server failures.
Use the coordinated procedure below. Never start a previous Compose file
that runs migrations automatically.

## Cash collection and refunds

- At checkout, customers see the known subtotal and pending delivery charge.
  The existing unpaid status means payment pending. Verify the **expected**
  amount after the delivery charge has been agreed.
- On the dispatched or delivered order record the courier's cumulative report,
  reference and evidence. A shortfall or excess stays visible. Investigate
  and record a corrected cumulative report when supported by evidence.
  Reports are never added together. Prior reports remain in Activity.
  Record a failed collection with a reason. A fresh report reopens review.
- **Verify COD collection** requires a matching report and independently
  entered full amount, reference and evidence. Only this step marks paid.
  **Reconcile cash received** separately records the exact gross amount
  actually received by the business, with its settlement reference.
  Keep unresolved differences open. Do not report net deposits as gross.
- **Initiate manual refund** records a pending amount against verified cash.
  Record the reason and check the remaining refundable balance. Only one
  request can be pending. Cancel an unexecuted refund with a reason if needed.
  Pay manually outside the application. Only then **Confirm refund paid** with
  the exact amount, a unique reference for the order and reconciliation notes.
  The ledger links settlement to initiation and initiation to verification and any inspection.
  Use **Reconcile refund** separately to match a completed repayment by exact amount and reference. Record supporting evidence. Do this for each partial repayment. Neither flag transfers funds.
  Cumulative completed refunds determine partially refunded or refunded.
  Never use a note as proof that the application moved money.

## Requests and inventory

Customers may request review at any stage from their own history. They see
the latest decision and status. One request can be open at once. An admin
can reject with a customer-visible reason. Before dispatch, approval cancels
the order and restores each proven order debit once. The approval event links
to the inventory increase IDs. A missing or inconsistent historical movement
blocks automatic restoration. Escalate for reconciliation.

After handoff, approval coordinates a return. Contact the courier and customer,
record outcomes and use **Record returned goods** after physical return.
An in-transit return closes as a failed delivery. A received order remains
received. Use **Inspect returned items** once all returned goods are present.
Record the actual quantity received per product, condition or test outcome and
the units authorised for resale. Enter zero for omitted or non-restockable
units as appropriate. Restock cannot exceed receipt or purchase quantities.
The inspection links the receipt and any stock movements in one transaction.
It finalises one return batch per order. Escalate split arrivals or corrections
before finalising. Never add the same units through manual adjustment.
No refund is automatic. For reviewed returns complete inspection before
initiating a refund. Policy on eligibility, costs and replacements remains open.

**Inventory** on the products page lists on-hand and available units. Search,
filter and page through results. Open a product to increase, decrease or set
stock with an adjustment reason and review the movement ledger. System order
debits have order IDs. Reservations affect availability only.

## API and controls

All endpoints use existing bearer sessions. The admin role and current grant
are required server-side. There is no separate finance role or two-person
approval. Review who holds administrator access before processing real cash.

| Endpoint | Purpose |
| --- | --- |
| GET /api/admin/summary | Current operational counts |
| GET /api/admin/customers | q and offset, 20 plus one lookahead |
| GET /api/admin/orders | scope live, history, attention or all, q, day, status, customer_id and offset |
| GET /api/admin/orders/{id} | Snapshot, customer, timeline, financial totals, currently available actions |
| POST /api/admin/orders/{id}/actions | Versioned command with action and mandatory note. Additional fields depend on the action |
| POST /api/orders/{id}/actions | Owner-only request, dispute or receive with version. Request and dispute require note |
| GET /api/orders/mine | Owner history and current request state without private operational evidence |

The generic PATCH status endpoint is retired. Use the version from the latest
read. Invalid bodies return 422, ownership mismatches 404, stale versions and
invalid transitions 409. Receipt replay returns the existing order. Refresh if
a competing cancellation or dispatch wins. The resulting state determines
whether a subsequent request concerns cancellation or return.

The service locks the order, validates the requested action and commits its
version and event together.

### Dispatch timing

Set `DISPATCH_HOLD_HOURS` in the backend environment (integer 0–8760).
The default of 24 preserves the previous operational review buffer until
the operator configures a delay. It is not an approved mandatory waiting
period, a legal requirement or a cancellation deadline. Set 0 for immediate
eligibility after preparation. The service persists server UTC creation plus
the configured delay at order creation. Changing configuration preserves
existing stored deadlines. Older rows without a deadline use creation time
plus the current setting. At the deadline dispatch becomes available.
The dashboard shows eligibility in Nepal time and offers an audited early
exception while waiting. Pending requests still block dispatch. This may
delay handoff but never extends a checkout reservation. Confirmed orders
have already consumed stock. Customers can request review at any stage.

Legacy confirmed, processing, shipped
and delivered statuses remain readable. Never infer historical verification
or restoration from status alone. Review legacy cases with incomplete evidence
manually. The ledger is append-only through the application. Database roles
and backup protection remain operational responsibilities.

The verification event is the COD payment transaction. Reports, failures,
settlement and refund events preserve references and exact integer NPR amounts.
Future wallets require provider-specific attempt and callback identities,
server-side verification, amount and currency matching and replay protection
before enabling any method. No browser redirect changes financial state.

## Database and Docker

A 404 on the inventory route can indicate an old API image. An up-to-date API
requires the inventory schema from 0005 and availability tables from 0006.
Check both the running image and database target. Frontend refresh alone
cannot upgrade the API. The Compose startup gate checks the migration head
without applying migrations. Rebuild after entry HTML, Vite config or dependency
changes. Both services use built source so an edited UI cannot hot-load against
a stale API. Rebuild and roll out both together. The frontend waits for API
health after the migration gate. A healthy old container alone does not establish
compatibility. Check deployed OpenAPI for inventory, summary and guest routes.

Owner procedure for an existing installation, during an approved maintenance window:

1. Confirm target identity, stop writers and prevent traffic to old workers.
   Follow the [recovery checklist](CATALOGUE.md#recovery-checklist). Take a
   database backup, verify a separate restore, and preserve local or container
   media before recreating anything. Compare [catalogue checks](ACCOUNTS_INVENTORY.md)
   and order counts before and after. Never remove volumes.
2. Build current images. Check `alembic current` with the new backend image.
   Only after backup and approval apply the chain in order. The following
   commands assume the verified database service is already running.

   ```sh
   docker compose build backend frontend
   docker compose run --rm --no-deps backend alembic current
   docker compose run --rm --no-deps backend alembic upgrade head
   docker compose run --rm --no-deps backend alembic current
   ```

3. Expect `0004_admin_revocation → 0005_inventory_accounts → 0006_checkout →
   0007_cart_merge → 0008_operations → 0009_guest_checkout → 0010_guest_events`. Revision 0008 adds operational
   columns, an order state/date index and the event ledger. It neither rewrites
   existing order states nor creates historical financial records. Revision 0009
   allows guest ownership without changing existing account links. Revision
   0010 allows guest actions without an account ID and retains a database
   actor requirement for administrative events. Confirm
   historical items, user IDs and movement counts after the upgrade. Use
   PostgreSQL for existing installations. SQLite is for fresh fixtures and
   refuses parent table rebuilds with dependent history. DDL needs
   locks. Verify checksums and media, then start the coordinated versions
   using `docker compose up -d --wait backend frontend`. Verify health,
   public products, images, admin login, inventory and customer history.
4. On failure keep writes paused. Use a tested forward correction or restore
   the coordinated database, media and compatible code to a separate target.
   Reconcile external custody and cash before reopening. Downgrade is refused.

Keep proxy and server logs free of search queries, credentials and payloads.
Compose disables access logs and proxy-header trust. Configure trusted ingress,
TLS, monitoring, throttling, privacy controls and restore drills before launch.

## Task 08 verification scope

The startup check rejects a mismatched revision without writing to the database.
Test the new images on a separate database and media directory. Rehearse
a fresh installation and the populated Task 07 upgrade. Check all administrator
routes with a provisioned disposable administrator. An anonymous 401 establishes
route presence only. Verify the catalogue, inventory counts, adjustment ledger,
guest and registered orders, cancellation, delivery, COD and inspected returns
against fixtures before scheduling an owner upgrade.

## Verification

Use [the dedicated PostgreSQL test setup](ARCHITECTURE.md) with PostgreSQL 16
and temporary schemas. Never point tests at the application database. Run
`python -m pytest -q` from backend with those test variables and an isolated
application URL. The operations tests exercise the 0004 readiness rejection,
historical row preservation, dispatch boundary, concurrent commands, COD,
refunds and ownership. From frontend run `npm run build`, then set CHROME_BIN
to a Chromium executable and run
`node --experimental-strip-types --test --test-concurrency=1 *.test.mjs`.
Set TEST_COMPOSE=1 only for a local populated rehearsal catalogue. The Compose
smoke test reads public data and intercepts protected actions. The accounts
browser test uses a separate temporary FastAPI database for actual writes.
