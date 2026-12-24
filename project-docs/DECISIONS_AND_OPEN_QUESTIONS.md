# Decisions, Assumptions, and Open Questions

## Task 08 owner direction

The final Task 08 owner instructions supersede the earlier mandatory sign-in, payment deferral, fixed cancellation window and fixed hold. COD is the only enabled method. Guest and account orders share the same review and fulfilment rules. Receipt never establishes payment. The dispatch delay is configurable. See [operations](../docs/OPERATIONS.md).

## Current business decision register

The CTO supplied the owner-approved direction recorded below. [Consolidated requirements](REQUIREMENTS.md) define the detailed outcomes. [Open questions](OPEN_QUESTIONS.md) tracks the remaining decisions. The original sections 1–5 below are retained for provenance. Where an old assumption differs, use the disposition in this table.

| Decision | Status | Disposition of earlier assumptions and repository conflicts |
|---|---|---|
| D1 · Market and stack | Retained | Nepal, NPR, ready stock and the original modular monolith remain in scope. International ambition applies to identity only. |
| D2 · Accounts | Approved, R2 | Offer guest COD and registered checkout. Only accounts have saved addresses and account history. |
| D3 · Catalogue | Approved, R3 | Six named categories replace demo taxonomy. Hardcoded storefront groups and seed content are provisional. |
| D4 · Reservations | Approved, R4 | Reserve on checkout review and deduct at confirmation. Guest holds expire or release without account grace. |
| D5 · Dispatch | Configurable, R7 | Use the configured eligibility time or a recorded early approval. Always block unresolved requests. |
| D6 · Requests | Approved, R8 | Review requests at every stage. Coordinate returns after handoff. |
| D7 · Delivery | Approved, R5 | Nationwide submission with manual confirmation replaces fixed charges, threshold advertising and guaranteed coverage. |
| D8 · Payments | Approved, R6 | COD only. Courier report, verification and reconciliation are separate. Both wallets are disabled. |
| D9 · Identity | Approved, R10 | English and the new palette replace the proposed forest palette. Final assets still need review. |
| D10 · Administration | Approved, R11 | Role management and the full operational dashboard are required. Specific role grants remain open. |

**Technical follow-up.** Current APIs use `/api`. Review versioning before changing clients. Use PostgreSQL for concurrency verification.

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
| Internal dispatch hold | Configurable operational safeguard. No mandatory duration. |
| Frontend | React + TypeScript |
| Frontend tooling | Vite + Node.js |
| Backend | Python + FastAPI |
| Database | PostgreSQL |
| ORM/migrations | SQLAlchemy + Alembic |
| Local orchestration | Docker Compose |
| Source control | GitHub |
| Architecture | Modular monolith |
| Admin | Protected admin dashboard |
| Payments | COD only. eSewa and Khalti remain disabled as Coming Soon. |
| Fulfilment | Manual fulfilment initially is the working assumption |

## 2. Important assumptions to confirm

1. Reservation extensions and saved items apply to accounts. Review abuse controls and recovery for lost guest codes.
2. Confirm final terms for cancellations, returns and refunds.
3. Select the deployment delay and staff exception procedure.
4. Decide account recovery and guest support verification policy.
5. Confirm future wallet providers and onboarding plans.
6. Courier: confirm courier company, service areas, rates, tracking process, and whether an API exists.
7. Delivery pricing is manually confirmed. Define how operators obtain and communicate the quote.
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
