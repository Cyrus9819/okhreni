# Production readiness checklist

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
