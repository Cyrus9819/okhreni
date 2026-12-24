# Unresolved decisions register

These questions do not change [approved outcomes](REQUIREMENTS.md). Record answers and approval evidence in the [decision register](DECISIONS_AND_OPEN_QUESTIONS.md), then update dependent contracts and tests.

| ID | Review needed | Question and affected work |
|---|---|---|
| Q1 | Engineering and security | Email login is implemented. Confirm account recovery and lost guest code handling. |
| Q2 | Product and engineering | Checkout review starts the reservation. When should the account extension prompt appear? How do quantity edits, partial availability, reacquisition and a Yes received exactly at expiry behave? Distinguish deliberate repeated confirmations from duplicate delivery. What abuse controls are acceptable without silently capping extensions? |
| Q3 | Product and engineering | Review cross-device and disconnected UX. Current account logout grace is bounded by ordinary expiry and the clock keeps running. Guest review uses an independent expiry. |
| Q4 | Operations | How should unavailable delivery and uncollected cash be escalated? |
| Q5 | Operations | Select the configured delay, exception oversight and customer notifications. Requests remain possible at all stages. |
| Q6 | Owner and policy review | Define returns, replacements, warranty, exchanges, refund eligibility, evidence, costs, settlement and stock inspection. Review early dispatch and cancellation wording, privacy, retention and customer terms for applicable Nepalese requirements. |
| Q7 | Fulfilment | Which courier, service areas, fee determination, tracking process and possible API apply? How are manual quotes recorded, communicated and accepted, and when is the final total confirmed? |
| Q8 | Owner and finance | Define settlement escalation, wallet onboarding and external refund evidence. COD is active. |
| Q9 | Owner and content | Supply approved catalogue data, quantities, prices, dimensions, materials, verified ratings, image rights, logo and final visual assets. Confirm contact channels, address, support hours and notifications. |
| Q10 | Owner and security | Which roles may grant roles, approve exceptions, decide cancellations, adjust stock, manage payments and inspect personal data or audit records? Define separation of duties and reporting metrics. |
| Q11 | Engineering and owner | Agree hosting region, provider, budget, domain, image storage, environment separation, backup retention, restoration targets and staging acceptance. No paid service is authorised here. |
| Q12 | Engineering | Review API versioning and compatibility, canonical NPR units, schema migration, secure session lifecycle, expiry processing, monitoring and concurrency strategy. |
