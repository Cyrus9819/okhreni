# Prioritised implementation roadmap

This is a technical recommendation for CTO review. No milestone is authorised or verified by this document. Use the [requirements](REQUIREMENTS.md), [open decisions](OPEN_QUESTIONS.md) and [acceptance plan](TEST_PLAN.md) together.

| Priority and sequence | Proposed work | Evidence before advancing |
|---|---|---|
| Critical · 1 | Resolve Q1–Q5 and Q7–Q8 where they affect transactions. Contain unsupported payment selection, inaccurate delivery promises, unsafe defaults and unrestricted shipment updates. | Recorded choices, unavailable methods rejected without side effects, no premature shipment path or unsupported promises. |
| Critical · 2 | Establish reproducible installs, isolated PostgreSQL CI, migration checks and permission tests. Review data model, API and rollback plan before schema changes. | Clean build, migration rehearsal and baseline tests with synthetic data. |
| Critical · 3 | Implement authoritative reservation expiry, order conversion, stock movements, cancellation release, hold enforcement and audited exceptions together with concurrency tests. | R4, R7 and R8 boundary and race cases pass across all mutation paths. No duplicate debit or release. |
| High · 4 | Complete secure account and role lifecycle, profile, history, catalogue, English storefront and dashboard, manual delivery workflow, returns and approved payment records. Resolve Q6, Q9 and Q10. | Permission, accessibility and customer/admin journeys pass. Approved policies and provisional content are distinguishable. |
| High · 5 | Prepare staging with Q11–Q12 resolved. Verify HTTPS, secrets, monitoring, restore, rollback and owner acceptance. | All original release gates satisfied before any customer pilot. Obtain explicit release approval. |
| Conditional · Wallet activation | Only after provider selection and merchant readiness, implement provider adapters, verified callbacks, expiry, refunds and reconciliation. | Approved sandbox evidence for success, mismatch, replay, failure and refund. Keep each wallet disabled until its gates pass. |
| Medium | Refine pagination, reporting definitions, query plans and reusable UI components. | Review representative catalogue and report loads. Retain required first-release features. |
| Low | Review optional exports and other enhancements after owner prioritisation. | Separate scope approval and permission review. |
