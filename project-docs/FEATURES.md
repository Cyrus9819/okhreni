# Feature Requirements

## Current scope

Use [R1–R11](REQUIREMENTS.md) alongside this original feature inventory. Sections 1.5–1.7 now require accounts and saved details for the private pilot. Sections 2.4 and 3.3 require timed reservations before order allocation. Sections 3.1–3.4 now include audited early dispatch, a separate cancellation request window, returns and manual delivery confirmation. Section 4 is subject to the activation gates in R6. Retain reporting, accessibility, security and historical record requirements.

## 1. Customer storefront

### 1.1 Navigation and home page
- Show OKHRENI branding, primary navigation, product discovery, and clear calls to action.
- Provide links to Shop, categories, About, Contact, and relevant policies.
- Include featured products or categories only when configured by an admin.
- Avoid fake ratings, fabricated testimonials, false scarcity, or unverified claims.

### 1.2 Catalogue
- List published and available products.
- Support category filtering, text search, sorting, and pagination or incremental loading.
- Display product name, price in NPR, image, and availability.
- Do not expose unpublished products to public APIs.

### 1.3 Product detail
- Show product name, description, multiple images, price, discount if valid, stock availability, category, and specifications.
- Show dimensions, materials, and capacity only when supplied and verified by the business.
- Never invent safety/load ratings or product specifications.
- Clearly communicate product availability.

### 1.4 Cart
- Add and remove items and change quantities.
- Show item subtotal and any applicable delivery estimate/charge.
- Revalidate all product IDs, prices, and quantities on the server during checkout.
- Never trust a price or discount supplied by the browser.

### 1.5 Checkout
- Collect only the information needed to fulfil the order.
- Private pilot checkout requires a registered, signed-in customer. Guest checkout is excluded.
- Capture customer name, phone, delivery address, locality/municipality/district, and delivery notes as required.
- Show an order summary and total before order submission.
- Validate delivery coverage and delivery charge using server-side rules.
- Prevent checkout of unpublished, unavailable, or insufficient-stock products.
- Provide an order reference after successful order creation.

### 1.6 Order status
- Customer can see a truthful order status using an authenticated account or a secure order lookup mechanism.
- Do not expose another customer's order by guessing an order ID.
- Do not mark an order shipped until it has actually been handed to the delivery provider or dispatched according to the owner's process.

### 1.7 Customer accounts — private pilot
Require registration and password login. Customers provide their full name, phone number and delivery address, can save their details and can view their own previous orders.

## 2. Admin dashboard

### 2.1 Authentication and permissions
- Admin login must be protected.
- Admin authorisation must be enforced by the backend, not merely by hiding frontend links.
- Use role-based permissions if more than one staff role is required.
- Provide secure logout and session/token expiry behaviour.

### 2.2 Dashboard
- Show useful operational figures: new orders, orders awaiting action, sales totals, low-stock products, and recent activity.
- Define date ranges and business meaning for every metric.
- Do not display fabricated or misleading analytics.

### 2.3 Product management
- Create, edit, publish, unpublish, and archive products.
- Manage product name, slug, description, price, discount, category, images, specifications, and stock relationship.
- Validate price and quantity values.
- Preserve historical order item names and unit prices even if a product is later edited or archived.

### 2.4 Inventory
- Show current stock and low-stock indicators.
- Allow authorised stock adjustments with a reason.
- Record inventory movements with actor, quantity change, reason, and timestamp.
- Use database transactions and appropriate locking/atomic updates to prevent overselling.
- Initial assumption: reserve/decrement available stock when an order is successfully created. Confirm the exact reservation and release rules before implementation.

### 2.5 Order management
- List and filter orders.
- View order items, customer details, totals, payment status, and shipment details.
- Support a controlled status lifecycle, for example: pending, confirmed/processing, ready for dispatch, shipped, delivered, cancelled.
- Validate status transitions on the backend.
- Record who changed status and when.
- Cancellation and refund actions must be auditable.

### 2.6 Payments
- Display provider, amount, currency, transaction reference, and payment status.
- Verify provider notifications server-side.
- Make webhook/callback processing idempotent.
- Never store card details or payment secrets in the application database unless a provider's approved integration explicitly requires a safe token/reference.

### 2.7 Reports
- Basic order and sales summaries with clear date filters.
- Export capability is optional and must respect admin permissions.
- Define whether totals include cancelled, refunded, delivery, or tax amounts.

## 3. Order and fulfilment rules

### 3.1 Internal 24-hour hold
- Internal operational rule: an order is not eligible for dispatch until 24 hours after order creation, unless an authorised admin explicitly handles an exceptional case under an approved policy.
- Store `created_at` and a server-calculated `cancellation_deadline` or `dispatch_eligible_at` in UTC.
- Do not calculate this deadline using the customer's device clock.
- The admin dashboard should clearly show remaining hold time and eligibility.
- A scheduled job is not required for correctness; dispatch eligibility must be checked by the backend whenever dispatch is attempted.
- Customer-facing copy must be truthful and comply with the final cancellation/returns policy and Nepal's applicable law. Do not falsely claim dispatch has occurred.

### 3.2 Cancellation
- Cancellation eligibility and process must be confirmed against the owner's policy and applicable law.
- Provide a clear cancellation request/action where required.
- Prevent dispatch while a valid cancellation request is unresolved.
- If payment has been captured, cancellation may require a refund workflow.
- Do not promise instant refunds unless the payment provider confirms that behaviour.

### 3.3 Stock reservation
- Initial assumption: reserve stock atomically when an order is accepted.
- If an order is cancelled or payment fails, release reserved stock according to the final payment/order policy.
- Define reservation expiry for unpaid online payments before implementation.
- Keep an inventory movement/audit record.

### 3.4 Dispatch and delivery
- Initial assumption: manual fulfilment and tracking updates in admin.
- Courier provider, delivery regions, rates, tracking format, and integration are TBD.
- Record actual dispatch time and tracking details only when known.

## 4. Payments — pending business confirmation
- Candidate methods: eSewa and Khalti.
- Cash on delivery is TBD.
- Merchant onboarding and test credentials are prerequisites.
- Implement provider-specific adapters behind a common payment interface where practical.
- Do not mark payment paid based only on a frontend redirect/query parameter.
