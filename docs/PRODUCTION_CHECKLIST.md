# Production readiness checklist

Use the [release gates](../project-docs/TEST_PLAN.md) and [decision register](../project-docs/DECISIONS_AND_OPEN_QUESTIONS.md). The original provider steps below apply before activating each selected wallet. Notification channels remain open. No pilot or production approval is implied.

- [ ] Confirm operational readiness for manual COD. Demonstrate backend rejection of unavailable methods and disabled wallet labels.
- [ ] Demonstrate reservation expiry, logout grace, stock reconciliation and cancellation release under concurrency.
- [ ] Demonstrate manual delivery confirmation, hold enforcement, audited exceptions and actual dispatch history.
- [ ] Review cancellation, returns, replacement and refund policies for applicable Nepalese requirements.
- [ ] Verify permission boundaries, approved English content and assets, staging acceptance, restore and rollback.

- [ ] Set unique high-entropy SECRET_KEY and database credentials.
- [ ] Restrict CORS to the production frontend origin.
- [ ] Add HTTPS, secure cookie/token strategy and rate limits.
- [ ] Configure transactional email/SMS and support contact.
- [ ] Complete eSewa/Khalti merchant onboarding.
- [ ] Implement provider-specific server-side verification and webhook signature checks.
- [ ] Add idempotency records for payment callbacks and duplicate delivery handling.
- [ ] Define refund/cancellation/stock-restoration rules and test race conditions.
- [ ] Add database backups, migrations in release pipeline, monitoring and alerts.
- [ ] Add privacy policy, terms, delivery, returns and refund policy.
- [ ] Run security review and production load/accessibility tests.
- [ ] Deploy to chosen cloud infrastructure; this repository does not deploy to AWS.
