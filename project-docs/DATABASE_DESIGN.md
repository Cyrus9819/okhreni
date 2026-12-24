# Database Design

## Schema review additions

The original entity list is a proposal. To support [R2–R11](REQUIREMENTS.md), review durable representations for saved details and items, reservation quantity, expiry and logout grace, conversion to order stock, manual delivery decisions and charges, cancellation and return requests, replacements, role grants and approval history. Preserve immutable order snapshots. Distinguish pending delivery cost from confirmed free delivery. Keep cancellation eligibility separate from dispatch eligibility.

**Engineering recommendation.** Link inventory movements to their cause and enforce once-only conversion and release across retries. Persist exception approver, UTC timestamp and reason separately from actual shipment time. Review constraints and transaction boundaries in PostgreSQL before approving migrations.

## 1. General rules

- PostgreSQL is the source of truth for orders, prices, stock, and payment state.
- Use primary keys, foreign keys, unique constraints, check constraints, and indexes deliberately.
- Use SQLAlchemy 2.x and Alembic migrations.
- Store timestamps as timezone-aware values in UTC.
- Use transactions for checkout, stock reservation, cancellation, and payment-state changes.
- Never rely on frontend values for authoritative prices or stock.

## 2. Initial entities

The exact schema must be reviewed before implementation. Avoid adding tables without a requirement.

### users
- id
- full_name
- email (nullable if phone-only login/guest model is chosen)
- phone
- password_hash (only if customer/admin password accounts are implemented)
- role or role relationship
- is_active
- created_at
- updated_at

### categories
- id
- name
- slug (unique)
- description
- is_active
- display_order
- created_at
- updated_at

### products
- id
- category_id
- name
- slug (unique)
- short_description
- description
- sku (unique if used)
- price_npr
- compare_at_price_npr (nullable)
- is_published
- created_at
- updated_at
- archived_at (nullable)

### product_images
- id
- product_id
- storage_key or provider asset identifier
- image_url or delivery URL
- alt_text
- display_order
- created_at

### inventory
- product_id (primary key / foreign key)
- on_hand_quantity
- reserved_quantity (if reservation model is used)
- low_stock_threshold
- updated_at

### inventory_movements
- id
- product_id
- quantity_delta
- movement_type/reason
- reference_type and reference_id (nullable)
- actor_user_id (nullable for system action)
- created_at

### addresses
- id
- user_id (nullable for guest order address snapshot)
- recipient_name
- phone
- address_line
- locality
- municipality
- district
- province
- delivery_notes
- created_at
- updated_at

### orders
- id
- public_order_number (unique, non-sequential/randomised where appropriate)
- user_id (required for account orders, null for guest orders with a guest identity)
- customer_name
- customer_phone
- delivery_address_snapshot (or structured snapshot fields)
- subtotal_npr
- delivery_fee_npr
- discount_npr
- total_npr
- currency (NPR)
- order_status
- payment_status
- created_at
- request_status and decision (no cancellation deadline)
- dispatch_eligible_at
- shipped_at (nullable)
- delivered_at (nullable)
- cancelled_at (nullable)
- updated_at

### order_items
- id
- order_id
- product_id (nullable if product later removed)
- product_name_snapshot
- sku_snapshot (nullable)
- unit_price_npr_snapshot
- quantity
- line_total_npr

Historical product name and price must be snapshots, not dynamically read from the current product record.

### payments
- id
- order_id
- provider
- provider_transaction_id (nullable; unique where appropriate)
- amount_npr
- currency
- status
- idempotency/reference key
- provider_response_reference (avoid storing sensitive payloads unnecessarily)
- created_at
- updated_at
- verified_at (nullable)

### order_status_history
- id
- order_id
- previous_status
- new_status
- changed_by_user_id (nullable for system)
- reason
- created_at

### audit_logs
- id
- actor_user_id
- action
- entity_type
- entity_id
- safe metadata (no secrets or unnecessary personal data)
- created_at

Optional tables such as carts, coupons, shipments, refresh tokens, and customer profiles should be added only after the associated feature decisions are confirmed.

## 3. Money representation

Use integer minor units or PostgreSQL NUMERIC with explicit precision; never use binary floating-point for money. Since NPR is commonly represented with paisa, choose and document one canonical storage convention. API values should be consistent and clearly labelled as NPR.

## 4. Inventory invariants

- Available stock must never become negative.
- Concurrent checkouts must not reserve the same units twice.
- Use a transaction and row-level locking or a safe conditional atomic update.
- Define whether `on_hand_quantity` includes reserved stock. Document the chosen model.
- Every manual adjustment and order reservation/release must create an inventory movement.
- Cancellation/payment failure must release reservations exactly once.

## 5. Order invariants

- Order totals are calculated on the server.
- Each order item stores the unit price at the time of purchase.
- A product price change must not change historical orders.
- Status transitions are validated in the service layer.
- `shipped_at` is populated only on actual dispatch.
- `dispatch_eligible_at` is calculated from trusted server time and persisted.
- Dispatch is blocked before eligibility and while a valid cancellation request is unresolved.

## 6. Indexes and constraints

Consider indexes on:
- products.slug, products.category_id, products.is_published
- orders.public_order_number, orders.created_at, orders.order_status, orders.payment_status
- order_items.order_id
- payments.order_id, payments.provider_transaction_id
- inventory_movements.product_id and created_at

Add unique constraints for public identifiers and provider transaction identifiers where semantics allow. Add check constraints for nonnegative prices/quantities and valid monetary amounts.

## 7. Migrations and data safety

- Every schema change uses an Alembic migration.
- Review generated migrations before applying.
- Never run destructive migrations against production without backup, review, and explicit approval.
- Seed development data only in non-production environments.
