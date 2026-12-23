# Shopping cart and checkout

## Customer journey

1. Use **Add to cart** on a product and open **Cart** to edit quantities,
   remove items or continue shopping. The badge counts units. Guest carts
   persist in local storage on this browser, including on shared devices.
   Only product IDs, quantities and a transfer UUID are saved. The storefront
   uses current public catalogue data for the estimated subtotal. No stock
   is reserved. Remove unavailable lines before continuing.
2. **Proceed to checkout** opens sign-in or registration at `/account#checkout`.
   Either authentication path merges saved items into the customer's cart.
   The browser clears the matching cart only after a confirmed transfer.
   Retry an interrupted transfer without editing the guest cart. If storage
   is inaccessible, **Continue to account** leaves the browser cart untouched
   and skips automatic checkout. Review the account cart first. Skipped units
   require cart review. Otherwise the checkout link starts the reservation.
   Signed-in Shop and Cart use the database directly. The session lives in
   memory within `/account`. Reloading requires sign-in again and retains
   the database cart. Changing that cart releases the current hold.
3. **Begin checkout** reserves the entire cart or returns an error. Check
   quantities, current NPR prices and the subtotal. Delivery charges require
   later confirmation. The subtotal excludes delivery and no payment is taken.
4. Select a saved address. If none exists, add one under Saved addresses and
   return to Cart. The server clock keeps running. Review recipient, phone,
   location, ward and instructions. **Confirm order** submits the selected ID,
   the reviewed address and the reservation ID. If the address changed,
   refresh and review it. If product terms changed, release and start again.
5. Confirmation displays the order reference, items and subtotal. The same
   snapshots appear in Order history. After an interrupted confirmation, check
   history before ordering again. Retrying the same reservation is safe.

The illustrative catalogue is for local rehearsal. Submission still creates
real database rows and deducts quantities. Use only isolated test data for
verification. Do not accept live orders against provisional products.

## Customer API

All operations require a current customer bearer session. The client sends
no authoritative identity, price, total, delivery fee, stock or payment status.
Access to another customer's reservation or address returns 404. Invalid body
fields produce 422. Conflicting state or insufficient units produce 409.

| Method and path | Input and result |
| --- | --- |
| POST /api/cart/merge | UUIDv4 merge_id and items (1–100 product_id and quantity pairs, 1–30 units each). Returns merge_id and skipped unit count. |
| GET /api/cart | Current lines, subtotal, reservation ID if live, expiry and server time (Unix seconds). |
| POST /api/cart/items/{product_id} | JSON quantity, added to the existing line. This is additive. Read the cart before retrying an ambiguous request. |
| PUT /api/cart/items/{product_id} | JSON quantity, absolute replacement. A product has one line per customer. Integers 1–30 only. |
| DELETE /api/cart/items/{product_id} | Remove a line. |
| DELETE /api/cart | Clear all lines. |
| POST /api/cart/checkout | Atomically reserve or return the current unchanged hold. Repeated starts do not extend the timer. |
| POST /api/cart/checkout/extend | JSON reservation_id and expected_expires. A stale deadline, expired reservation or request outside the final minute returns 409. |
| DELETE /api/cart/checkout?reservation_id=… | Release only the indicated current reservation and retain the cart. |
| POST /api/orders | JSON reservation_id and address_id. The browser also sends reviewed_address (address fields without id and is_default) for comparison only. Returns 201 and the order, including on replay. |
| GET /api/orders/mine | Existing owner-only history with delivery_pending. |

**Breaking change for direct API callers.** The previous POST /api/orders
body containing order lines, payment method and free-form delivery details is
rejected. It could bypass a hold and apply an unapproved delivery fee. The
existing order route, service, tables and ledger handle the new contract.
Only authenticated customers can submit orders. No payment option is available.

Merge preserves existing lines and combines repeated IDs up to available stock
and 30 units per product. Hidden or missing items contribute to the skipped
count. A receipt commits with the cart changes. Replaying the same UUID returns
the original result for its owner and 409 for another customer. Editing a guest
cart creates a new UUID, so avoid concurrent edits during transfer.

## Reservations and stock

`RESERVATION_SECONDS` is a backend setting, default 300, range 30–3600.
Each checkout has a fixed server deadline. Count a hold only when its state
is active, its deadline is strictly in the future and any logout grace is
still live. At equality, availability returns immediately without a scheduled
job. Storage can still say active until the next owner transition retires
the row. The expiry predicate is always applied when counting held units.

- Released, expired and converted rows are terminal. Cart lines survive
  release and expiry. A retry after expiry rechecks availability with a new ID.
- An explicit extension in the last minute adds 600 seconds to the current
  deadline after locked revalidation. A repeated request for the same observed
  deadline cannot add time again. Further deliberate extensions are possible
  in each subsequent final minute. There is no silent storefront renewal.
- Explicit logout adds a five-minute grace deadline. The earlier of grace
  and ordinary expiry wins. A successful login before both deadlines removes
  grace and retains the original expiry. Closing a tab or losing the connection
  does not pause the timer. The browser countdown is advisory.
- The last-minute prompt and earlier-deadline rule are engineering choices
  pending owner review of [Q2–Q4](../project-docs/OPEN_QUESTIONS.md).
  Review repeated-hold abuse controls and clock synchronisation before launch.

Public stock and admin available units equal physical stock less the sum of
live holds, floored at zero. Cart availability includes the owner's own hold.
Admin status and thresholds still use physical stock. A manual adjustment
cannot reduce stock below live commitments. The movement ledger records
physical changes only. Temporary holds have their own reservation records.

## Transaction boundaries

Customer writes lock the authenticated user row. Checkout locks product rows
in ID order before reading competing holds. Inventory changes use the same
product lock. The reservation records quantities, catalogue revisions and
prices. Confirmation rechecks publication, stock, price, revision, address
ownership, cart contents and expiry. It rejects subtotals outside the existing
signed integer money range. The order stores the recipient and Nepal address
as JSON text, phone separately and product names, quantities and unit prices
on order items. Later address or product edits cannot change these snapshots.

The reservation ID is the idempotency key. Conversion creates one order,
one system movement per line and the matching stock debits. It marks the
reservation converted and clears the cart in that transaction. On rollback
none of these changes persist. A retry after commit returns the existing
owner's order without touching a subsequent cart.

The initial order status is pending_confirmation, payment method undecided
and payment status unpaid. While delivery_pending is true, total_npr is
provisional and equals subtotal_npr. The non-null delivery_fee_npr stores
zero as a placeholder for an unknown charge. This does not promise free
delivery. Operational handling of outstanding orders, charge rejection,
cancellation, payment and dispatch remains outside this implementation.

## Migration and verification

Revision `0006_checkout` follows `0005_inventory_accounts`. It introduces
cart_items (user/product primary key), reservations (one active per user via
a partial unique index, unique converted order), held_items (reservation/product
primary key and product lookup index) and orders.delivery_pending (false
for historical rows). It makes no product, stock, address or user updates.
Revision `0007_cart_merge` adds the forward-only cart_merges receipt table
with a unique merge ID, customer foreign key and skipped unit count.
Upgrade only after a verified backup and coordinated worker shutdown as in
the [recovery checklist](CATALOGUE.md#recovery-checklist). Older API workers
must not remain online because they could bypass holds. Verify the target and
revision before an authorised `alembic upgrade head`. Downgrade refuses to
discard carts and replay history. Use a forward fix or a verified coordinated
restore. Preserve media separately.

Use the [isolated test setup](ACCOUNTS_INVENTORY.md#local-verification).
Run the complete backend suite with a dedicated PostgreSQL 16 service.
The browser test uses a disposable FastAPI/SQLite server and the built
frontend. Its accelerated countdown is a UI check. The backend tests exercise
expiry boundaries, concurrent transactions and replay independently.
