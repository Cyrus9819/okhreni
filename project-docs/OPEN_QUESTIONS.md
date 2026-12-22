# Unresolved decisions register

These questions do not change [approved outcomes](REQUIREMENTS.md). Record answers and approval evidence in the [decision register](DECISIONS_AND_OPEN_QUESTIONS.md), then update dependent contracts and tests.

| ID | Review needed | Question and affected work |
|---|---|---|
| Q1 | Engineering and security | Which login identifier and account recovery design should the private pilot use? |
| Q2 | Product and engineering | What starts a reservation? When should the prompt appear? How do quantity edits, partial availability, reacquisition and a Yes received exactly at expiry behave? Distinguish deliberate repeated confirmations from duplicate delivery. What abuse controls are acceptable without silently capping extensions? |
| Q3 | Product and engineering | What happens on browser closure, lost connection, session expiry, device switching, simultaneous devices or logout on one device? Does remaining time pause during grace? Which deadline wins when ordinary expiry overlaps grace? What happens exactly at five minutes? |
| Q4 | Operations and engineering | When does a hold convert to committed order stock? How are unconfirmed delivery, unavailable routes, rejected charges, COD refusal, failed or unpaid payments and expiry handled? How are partial releases reconciled? |
| Q5 | Operations and policy | Define the exact cancellation boundary, concurrent requests and dispatch, review, rejection, notification, exceptional authority and any weekend, holiday or payment-delay handling. Keep the 24-hour default and unresolved-request block. |
| Q6 | Owner and policy review | Define returns, replacements, warranty, exchanges, refund eligibility, evidence, costs, settlement and stock inspection. Review early dispatch and cancellation wording, privacy, retention and customer terms for applicable Nepalese requirements. |
| Q7 | Fulfilment | Which courier, service areas, fee determination, tracking process and possible API apply? How are manual quotes recorded, communicated and accepted, and when is the final total confirmed? |
| Q8 | Owner and finance | Is COD approved for the pilot? Record that decision before activation. Define collection and reconciliation. Which wallets will launch, when are merchant approval, official documentation, sandbox, callbacks and settlement/refund processes available? |
| Q9 | Owner and content | Supply approved catalogue data, quantities, prices, dimensions, materials, verified ratings, image rights, logo and final visual assets. Confirm contact channels, address, support hours and notifications. |
| Q10 | Owner and security | Which roles may grant roles, approve exceptions, decide cancellations, adjust stock, manage payments and inspect personal data or audit records? Define separation of duties and reporting metrics. |
| Q11 | Engineering and owner | Agree hosting region, provider, budget, domain, image storage, environment separation, backup retention, restoration targets and staging acceptance. No paid service is authorised here. |
| Q12 | Engineering | Review API versioning and compatibility, canonical NPR units, schema migration, secure session lifecycle, expiry processing, monitoring and concurrency strategy. |
