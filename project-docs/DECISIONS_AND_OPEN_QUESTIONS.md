# Decisions, Assumptions, and Open Questions

## Current business decision register

The CTO supplied the owner-approved direction recorded below. [Consolidated requirements](REQUIREMENTS.md) define the detailed outcomes. [Open questions](OPEN_QUESTIONS.md) tracks the remaining decisions. The original sections 1–5 below are retained for provenance. Where an old assumption differs, use the disposition in this table.

| Decision | Status | Disposition of earlier assumptions and repository conflicts |
|---|---|---|
| D1 · Market and stack | Retained | Nepal, NPR, ready stock and the original modular monolith remain in scope. International ambition applies to identity only. |
| D2 · Accounts | Approved, R2 | CTO approved mandatory registration and password login for the private pilot. This supersedes the guest assumption below. Require saved details and access to previous orders. |
| D3 · Catalogue | Approved, R3 | Six named categories replace demo taxonomy. Hardcoded storefront groups and seed content are provisional. |
| D4 · Reservations | Approved, R4 | Timed reservations precede order allocation. The old order-only deduction assumption is insufficient. Conversion and unpaid-order release rules need design. |
| D5 · Fulfilment | Approved, R7 | Keep the hold. Authorised, recorded early approval is the only permitted time exception. The generic status setter cannot substitute for dispatch. |
| D6 · Cancellation and returns | Approved, R8–R9 | The request window is now defined separately from the hold. Actual dispatch routes subsequent requests to returns. Refund mechanics remain open. |
| D7 · Delivery | Approved, R5 | Nationwide submission with manual confirmation replaces fixed charges, threshold advertising and guaranteed coverage. |
| D8 · Payments | Conditional, R6 | COD activation needs separate recorded approval. Wallet visibility is approved, processing is not. Existing checkout acceptance does not establish approval. |
| D9 · Identity | Approved, R10 | English and the new palette replace the proposed forest palette. Final assets still need review. |
| D10 · Administration | Approved, R11 | Role management and the full operational dashboard are required. Specific role grants remain open. |

**Engineering conflicts for review.** The initial API specifies `/api/v1` while the client and server use `/api` and different admin methods. Review a compatible transition or document an agreed alternative. The proposed schema allows adaptation but must support all invariants. SQLite fallback and SQLite CI cannot establish PostgreSQL concurrency guarantees. The implementation README describes intended MVP features, including a product detail experience absent from the current UI. Verify each claim before treating it as delivered.

## Original decision record and change process

This document prevents Codex from silently inventing business requirements. Update it whenever a decision is confirmed.

## 1. Current decisions

| Topic | Current decision |
|---|---|
| Business | OKHRENI |
| Market | Nepal only at launch |
| Product category | Calisthenics equipment |
| Product availability | Products are ready stock |
| Currency | NPR |
| Internal dispatch hold | 24 hours after order creation before dispatch eligibility |
| Frontend | React + TypeScript |
| Frontend tooling | Vite + Node.js |
| Backend | Python + FastAPI |
| Database | PostgreSQL |
| ORM/migrations | SQLAlchemy + Alembic |
| Local orchestration | Docker Compose |
| Source control | GitHub |
| Architecture | Modular monolith |
| Admin | Protected admin dashboard |
| Payments | eSewa and Khalti are candidates, not yet confirmed |
| Fulfilment | Manual fulfilment initially is the working assumption |

## 2. Important assumptions to confirm

1. Stock reservation: working assumption is to reserve stock when an order is successfully created. Confirm whether COD and unpaid online orders follow the same rule.
2. Cancellation: define customer-facing cancellation rights, internal workflow, cut-off, and refund process. Ensure policy complies with applicable Nepal law.
3. 24-hour hold: internal dispatch eligibility rule. Confirm how exceptions, weekends, public holidays, and payment delays are handled.
4. Accounts: guest checkout is the initial assumption; confirm guest-only, optional account, or mandatory account.
5. Payment methods: confirm eSewa, Khalti, both, and/or cash on delivery.
6. Courier: confirm courier company, service areas, rates, tracking process, and whether an API exists.
7. Delivery pricing: confirm flat rate, district/zone-based rates, free-delivery threshold, or manual quote.
8. Product catalogue: owner must supply product names, descriptions, prices, images, specifications, verified load ratings, and stock.
9. Returns/warranty: owner must approve policy and warranty terms.
10. Branding: owner must supply logo and approve visual direction.
11. Contact and support: confirm phone, email, social links, business address, and support hours.
12. Hosting/domain: agree budget and hosting region/provider before creating paid resources.
13. Notifications: decide whether order updates use email, SMS, messaging app, or dashboard only.
14. Admin roles: confirm whether there is one owner account or multiple staff roles.

## 3. Payment prerequisites

For each selected provider, obtain:
- Merchant account approval.
- Current official integration documentation.
- Sandbox/test credentials.
- Callback/webhook configuration.
- Settlement and refund process details.
- Production credentials through a secure channel.

Never paste live secrets into chat, Codex prompts, source code, or GitHub.

## 4. Legal and customer policy review

Before launch, the business owner must approve customer-facing terms for orders, cancellation, returns, refunds, privacy, delivery, and warranty. Have the final policies checked against applicable Nepal consumer-protection and privacy requirements. Technical implementation does not itself establish legal compliance.

## 5. Change control

When a decision changes:
1. Update this file.
2. Update affected feature, architecture, database, API, security, and test documents.
3. Ask Codex to summarise the impact before implementing.
4. Add or update tests for the changed rule.
