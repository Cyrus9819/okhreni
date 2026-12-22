# OKHRENI — Project Brief

Read this initial brief with the [approved scope](REQUIREMENTS.md). The internal hold remains mandatory by default with recorded authorised exceptions. Password accounts, timed reservations, manual delivery confirmation, cancellations, returns, replacements and role administration now form part of the target. The [register](DECISIONS_AND_OPEN_QUESTIONS.md) distinguishes open choices from approvals.

## 1. Product vision

OKHRENI is a Nepal-focused online store selling calisthenics equipment. The platform should provide a trustworthy, polished shopping experience and practical tools for the business owner to operate the store.

The quality bar is a modern specialist fitness e-commerce experience. GORNATION may be used as a high-level quality reference for clarity, product presentation, navigation, and shopping usability. Do not copy its branding, wording, distinctive layouts, assets, or protected design elements. OKHRENI must have its own identity.

## 2. Business context

- Business name: OKHRENI.
- Market at launch: Nepal only.
- Currency: Nepalese rupees (NPR).
- Product category: calisthenics and bodyweight-training equipment.
- Products are ready stock before customers order.
- The business intends to hold an order for an internal 24-hour period before it becomes eligible for dispatch.
- The internal hold is an operational rule. Customer-facing messages must remain truthful about order and shipment status and must not misstate customer rights or applicable policy.
- The owner will manage fulfilment and shipment updates through the admin dashboard initially unless a courier integration is later confirmed.

## 3. Goals

1. Let customers browse and understand products easily on mobile and desktop.
2. Let customers add products to a cart and place orders reliably.
3. Support Nepal-specific payment methods once merchant accounts and integration details are available.
4. Prevent overselling and incorrect order totals.
5. Give the owner secure tools to manage products, stock, orders, and customers.
6. Make the platform testable, maintainable, observable, and deployable.
7. Keep the architecture understandable to a small team.

## 4. Initial scope

### Customer experience

- Home page and product discovery.
- Product catalogue and category browsing.
- Product detail pages with images, specifications, price, and stock availability.
- Search and basic filtering.
- Shopping cart.
- Checkout with customer contact and delivery address.
- Order confirmation and order-status lookup.
- Informational pages such as About, Contact, Shipping, Returns, and Privacy, populated with owner-approved content.
- Responsive and accessible UI.

### Admin experience

- Protected admin sign-in.
- Dashboard summary.
- Product and category management.
- Product image management.
- Inventory visibility and stock adjustments.
- Order management and status updates.
- Payment status visibility.
- Customer and address information needed to fulfil orders.
- Basic sales and order reporting.
- Audit trail for sensitive administrative actions.

## 5. Out of scope for the first release unless approved

- Multi-vendor marketplace.
- Multiple countries or currencies.
- Native iOS or Android applications.
- Microservices.
- Complex loyalty programme.
- Automated courier integration before a courier/provider is selected.
- AI shopping assistant.
- Subscription products.
- Multi-warehouse stock management.
- Advanced marketing automation.

## 6. Success criteria

The first release is acceptable only when:

- Customers can browse published products and view accurate product information.
- Server-side checkout validation uses authoritative prices and stock.
- Orders are persisted correctly and can be managed by authorised admins.
- Stock cannot be oversold under concurrent checkout attempts.
- Payment success is verified server-to-server where the provider supports it; browser redirects alone are not trusted.
- Cancellation, payment failure, duplicate callbacks, and refunds are handled safely.
- Admin-only operations cannot be performed by customers.
- Core automated tests pass.
- The application runs from documented Docker Compose instructions.
- Backups, logs, secrets management, HTTPS, and deployment/rollback procedures are documented.
- The owner has reviewed and accepted the customer experience and business policies.

## 7. Constraints

- Launch market is Nepal.
- Use NPR for displayed prices.
- Keep initial architecture simple: one frontend application, one backend application, and one PostgreSQL database.
- Prefer free/local development tooling where practical; production hosting, domain, email/SMS, image storage, and payment-provider charges may still apply.
- Do not assume any payment provider, courier, hosting vendor, or business policy is final until confirmed.

## 8. Product content required from the owner

Before launch, obtain:
- Final logo and brand assets.
- Product catalogue, descriptions, prices, images, dimensions, materials, and confirmed load/weight ratings.
- Stock quantities.
- Delivery coverage and delivery charges.
- Contact details and business address if to be published.
- Returns, exchanges, warranty, cancellation, and privacy policies.
- Payment merchant accounts and test/live credentials through secure channels.
