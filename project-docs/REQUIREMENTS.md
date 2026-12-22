# OKHRENI consolidated requirements

This document defines the target product. The [decision register](DECISIONS_AND_OPEN_QUESTIONS.md) identifies changes to the original baseline. Apply those changes only to the named rules. Keep all compatible requirements in the [brief](PROJECT_BRIEF.md), [feature inventory](FEATURES.md), [security requirements](SECURITY.md), [test plan](TEST_PLAN.md) and [deployment plan](DEPLOYMENT.md). [Open questions](OPEN_QUESTIONS.md) require review before dependent behaviour is finalised.

## Approved scope

| ID | Required behaviour |
|---|---|
| R1 | Launch in Nepal only. Display NPR. Sell ready stock. International brand ambition does not expand launch territories or currencies. Retain the modular monolith and protected dashboard. |
| R2 | Private pilot customers must register and log in with a password to check out. Collect full name, phone number and delivery address. Customers can save their details and view their own previous orders. Keep historical order information independent of later profile edits. Guest checkout is outside pilot scope. |
| R3 | Start with Pull-up equipment, Parallettes, Dip equipment, Resistance training, Gymnastics equipment and Accessories. Use [GORNATION](https://www.gornation.com/) only as a category and shopping usability reference. Write original OKHRENI descriptions and use appropriately licensed images. Label the initial sample catalogue **Provisional**. Obtain owner approval for actual products, specifications, safety ratings, prices and quantities before publication. |
| R4 | Apply the reservation rules below on the backend. Prevent overselling and negative inventory. Preserve a movement history. |
| R5 | Accept order submissions across Nepal. Confirm serviceability and delivery charges manually before fulfilment. Explain this at checkout. Do not promise nationwide delivery, a fixed charge or free delivery. Show known amounts and identify pending charges clearly. The backend remains authoritative for prices, discounts, approved charges and totals. |
| R6 | COD is proposed for the pilot and requires recorded business approval before activation. Show eSewa and Khalti disabled with “Coming soon” until merchant approval and complete integration. Reject unconfigured methods on the backend before creating orders or consuming additional stock. Never simulate successful payment. Keep server verification and idempotent callback requirements. |
| R7 | Hold orders internally for 24 hours from creation using server time and persisted UTC eligibility. Only authorised admins may approve early dispatch. Record the approving admin, timestamp and reason. An unresolved cancellation request blocks dispatch even with an exception. Record actual dispatch time and known tracking information only when dispatched. Approval alone never changes an order to shipped. |
| R8 | Customers have 24 hours from order creation to **request** cancellation. An authorised admin may approve exceptional cancellation before dispatch. After actual dispatch use returns, including when dispatch was early. Approved cancellation restores stock exactly once. Track request, decision, actor and resulting inventory action. |
| R9 | Customers can request returns or replacements. For OKHRENI mistakes, take a customer-first approach without an arbitrary internal deadline. Review all policies for applicable Nepalese consumer-protection requirements before publication. Refund and replacement procedures remain open. |
| R10 | Use English throughout both storefront and dashboard. Apply the [brand direction](DESIGN_GUIDE.md) consistently and retain accessible, responsive interaction requirements. |
| R11 | Enforce secure authentication and role-based permission checks on the backend for all administrative operations listed below. Preserve historical order records and important action history. |

## R4 · Customer reservation lifecycle

| Event | Required outcome |
|---|---|
| Initial reservation | Reserve available units for five minutes. The trigger needs confirmation. |
| Customer confirms “Yes” | Extend the existing reservation by ten minutes. Each repeated Yes adds another ten minutes. |
| Customer selects “No” | Release immediately. |
| Customer logs out | Start a five-minute grace period. |
| Customer logs back in within grace | Restore the existing reservation and its remaining time without creating a second reservation. |
| Customer does not return within five minutes | Release the reserved stock. |
| Reservation expires | Release availability on the backend. Keep the product visible in the customer’s saved items without a reservation. |

These pre-order timers are separate from the post-order dispatch hold and cancellation window. Resolve competing timers and conversion to an order under [Q2–Q4](OPEN_QUESTIONS.md). A browser countdown cannot decide stock availability.

## R11 · Protected dashboard

Authorised admins need the following capabilities, subject to their assigned permissions.

- Add, edit and archive products, including product information, images and specifications. Manage categories and preserve historical order item names and prices.
- Adjust inventory with reasons, inspect movements and see low stock.
- Manage orders, review eligibility and dispatch, record exceptions and inspect shipment history.
- Review cancellations, returns and replacement requests. View customers and their order histories.
- Manage payment records and view operational and sales summaries with defined reporting periods.
- Manage authorised admin roles and inspect a safe audit trail of important actions.

## Implementation evidence

The repository inspection found partial account, catalogue, cart, order, role-check and admin features. It found no timed reservation lifecycle, dispatch gate, cancellation request workflow, returns workflow or complete payment integration. Existing sample data, delivery claims and selectable payment options are not approved launch content. No runtime acceptance is implied. See the [implementation notes](../docs/ARCHITECTURE.md) and [acceptance scenarios](TEST_PLAN.md).
