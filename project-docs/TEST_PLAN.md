# Test Plan and Acceptance Criteria

## Acceptance additions for the consolidated requirements

These are proposed tests, **not executed results**. Retain sections 1–6 below. Use controlled server time, isolated PostgreSQL, synthetic accounts and approved sandbox providers. Keep unresolved outcomes explicitly pending under [Q1–Q12](OPEN_QUESTIONS.md).

| Scenario | Expected evidence |
|---|---|
| R1–R2 · Account and ownership | Verify that guest checkout is unavailable and the backend rejects unauthenticated orders. Register and sign in with a password, save full name, phone and delivery address, sign back in and view previous orders. A different customer cannot read or change these records. Profile edits leave earlier order snapshots intact. |
| R3 · Catalogue | Verify all six named categories against R3 including non-sequential IDs. Verify provisional labels, licensed image records and original copy. Authorised edits and archive preserve old order items. |
| R4 · Extension | At initial allocation show five minutes. Two distinct Yes actions before expiry add ten minutes each to the deadline. Replaying one request must not count as a new confirmation. Selecting “No” releases stock immediately. |
| R4 · Expiry | Check just before, at and after the five-minute deadline without browser activity. Once expired the stock is available to others and the saved item remains visible and unreserved. A stale client cannot claim it. |
| R4 · Logout | Use a reservation with more than five minutes remaining. Return within grace and verify the same reservation and remaining time. In a separate case stay logged out for five minutes and verify a single release. Test overlapping expiry, exact return boundary, closure, offline and multi-device races after Q2–Q3. |
| R4 · Concurrency | Race two customers for one unit, then race expiry, extension, conversion and admin adjustments. At most one allocation succeeds for the unit. No negative quantities, duplicate debits or duplicate releases. Reconcile movements. |
| R5 · Delivery | Accept submissions from different Nepal locations without guaranteed coverage or fixed-rate claims. Show pending charges distinctly. Block fulfilment until availability and charges are manually confirmed. Verify backend totals and test failed confirmation per Q7. |
| R6 · Payment gating | Verify disabled eSewa and Khalti options display “Coming soon”. Direct unconfigured requests create no order, payment success or extra deduction. Require recorded COD approval before pilot use. Run original provider cases only in approved test mode. |
| R7 · Hold | Before 24 hours, including one second before, reject ordinary dispatch through every route. At 24 hours and later require all other conditions and actual dispatch. Browser clock changes do not affect UTC eligibility. |
| R7 · Exception | Deny unauthorised or incomplete approvals. Record approving admin, time and reason. Approval alone leaves shipment time empty. Allow eligible early handoff only with approval. An unresolved cancellation blocks both ordinary and exceptional dispatch. |
| R8 · Cancellation | Accept an in-window request before dispatch. After the window require authorised exceptional approval before dispatch. Resolve the exact boundary under Q5. Race dispatch with a request and retry approval. Verify consistent history and exactly one stock restoration for an approved cancellation. |
| R8–R9 · After dispatch | Even for early shipment, route subsequent requests to returns. Exercise both return and replacement requests. No arbitrary internal cutoff for an OKHRENI mistake. Review refund and replacement outcomes after Q6. |
| R10 · Design | Review English text, palette, subtle architectural motifs, touch, keyboard, contrast, focus and reduced motion on storefront and dashboard across all original device sizes. |
| R11 · Admin | Exercise every dashboard action in R11 with permitted and denied roles, including granting roles. Verify backend denial, order history, stock reasons, audit attribution and no unnecessary sensitive data in logs. |

The original end-to-end payment step is conditional on the approved method. Early dispatch tests below assume no authorised exception unless explicitly testing that path.

## 1. Testing strategy

Use a testing pyramid:
- Unit tests for business rules and pure functions.
- Integration tests for API, database, transactions, and provider adapters.
- End-to-end tests for important customer and admin journeys.
- Manual exploratory testing for usability and real-device layout.

Do not treat a successful build as proof that the application works.

## 2. Backend tests

### Catalogue
- Only published products appear publicly.
- Search, category filters, sorting, and pagination work.
- Archived/unpublished products cannot be purchased.

### Checkout and pricing
- Server recalculates product prices and totals.
- Manipulated browser prices are ignored.
- Invalid quantities are rejected.
- Delivery fee is calculated by approved server rules.
- Insufficient stock returns a conflict response.
- Order and order items are persisted atomically.

### Inventory
- Concurrent checkout cannot oversell.
- Stock reservation is recorded.
- Cancellation releases reserved stock exactly once.
- Manual adjustments require permission and a reason.
- Inventory movement history is accurate.

### Orders and 24-hour hold
- Deadline is calculated from trusted server time.
- Time is stored timezone-aware in UTC.
- Dispatch is blocked before eligibility.
- Dispatch is blocked while a valid cancellation request is unresolved.
- Dispatch is allowed only after eligibility and valid admin action.
- `shipped_at` is set only when dispatch is recorded.
- Invalid status transitions are rejected.

### Payments
- Successful provider verification updates payment once.
- Failed payment does not mark an order paid.
- Duplicate callbacks are idempotent.
- Invalid signature/token is rejected.
- Amount, currency, and order reference mismatches are rejected.
- Refund state is represented accurately.

### Authorisation
- Anonymous user cannot access admin endpoints.
- Customer cannot access admin endpoints.
- Customer cannot read another customer's order.
- Admin can perform permitted operations.
- Inactive/revoked accounts cannot continue using protected access.

## 3. Frontend tests

- Product list and detail render correctly.
- Loading, empty, error, and success states are visible.
- Cart quantity and removal work.
- Checkout validation is understandable.
- Responsive layouts work on mobile and desktop.
- Keyboard navigation and focus states work.
- Admin pages are protected in the UI, while backend remains the actual security boundary.
- No visible control is inert or misleading.

## 4. End-to-end scenarios

1. Customer browses a product and adds it to cart.
2. Customer checks out with valid delivery information.
3. Backend creates the order and reserves stock.
4. Payment is completed and verified in provider test mode.
5. Admin sees the order.
6. Before dispatch eligibility, dispatch attempt is blocked.
7. After eligibility, admin records dispatch and tracking details.
8. Customer sees truthful shipment status.
9. Cancellation flow is tested, including stock release and refund where applicable.
10. Two customers attempt to buy the final unit; only one succeeds.

## 5. CI checks

At minimum:
- Backend formatting/linting.
- Backend unit and integration tests.
- Frontend linting and type checking.
- Frontend production build.
- Dependency/security checks where practical.
- Docker Compose configuration validation.

Use test databases and provider sandbox credentials. CI must never use production payment credentials or production customer data.

## 6. Release gates

Do not release until:
- Critical and high-severity defects are resolved or formally accepted.
- Core checkout, payment, inventory, cancellation, and admin permission tests pass.
- Database migrations have been reviewed.
- Backup and restore have been tested.
- Production environment variables and HTTPS are configured.
- Owner has reviewed content, policies, prices, and delivery rules.
- Owner has accepted the staging website.
- Rollback procedure is available.
