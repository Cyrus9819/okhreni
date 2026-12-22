# Security Requirements

## Additional access-control checks

Apply the controls below to [R2–R11](REQUIREMENTS.md). Enforce ownership for saved addresses, saved items, reservations and service requests. Require backend permissions for role changes, inventory, dispatch exceptions, cancellations, returns and payments. Log important decisions with safe actor and time attribution. Logout must end authenticated access even when stock remains in grace. The server owns timing and availability. Review replay, multiple devices and repeated confirmation abuse under [Q2–Q3](OPEN_QUESTIONS.md).

## 1. Security principles

- Treat all browser input as untrusted.
- Enforce authorisation in the backend.
- Apply least privilege.
- Keep secrets out of Git, logs, screenshots, prompts, and committed documentation.
- Use HTTPS in staging and production.
- Prefer secure defaults and explicit configuration.
- Do not claim the application is secure solely because automated checks pass.

## 2. Authentication and authorisation

- Hash passwords using a modern password-hashing algorithm such as Argon2id through a maintained library if password authentication is selected.
- Never store plaintext passwords.
- Protect admin routes and API operations on the backend.
- Use role-based access control if staff roles are required.
- Apply rate limits to login, OTP, and sensitive endpoints.
- Use secure cookie/session settings if cookie-based authentication is selected.
- Define expiry, refresh, logout, and revocation behaviour.
- Avoid leaking whether sensitive accounts exist.

## 3. Payment security

- Use official provider integration documentation and merchant test environments.
- Keep provider secrets in environment/secret storage, never frontend code.
- Verify payment status server-to-server where supported.
- Verify order reference, amount, currency, and transaction identity.
- Make callback processing idempotent.
- Do not trust a redirect query parameter as proof of payment.
- Do not store cardholder data.
- Log safe transaction references, not secrets or sensitive payloads.

## 4. Application security

- Validate and constrain all inputs.
- Use SQLAlchemy parameterised queries; do not concatenate untrusted SQL.
- Prevent IDOR by checking resource ownership and permissions.
- Protect against CSRF where cookie authentication is used.
- Configure CORS narrowly for known frontend origins.
- Set secure headers.
- Restrict upload file types, size, and content; do not trust file extensions alone.
- Use safe image storage and delivery.
- Avoid rendering untrusted HTML.
- Keep dependencies updated and scan for known vulnerabilities.
- Return safe errors without stack traces or secrets.

## 5. Data protection

- Collect only data needed to fulfil orders.
- Restrict access to customer contact and address details.
- Define retention and deletion rules with the business owner and applicable law.
- Do not put personal data in analytics or application logs unnecessarily.
- Protect backups and test restoration.
- Use separate credentials for development, staging, and production.

## 6. Operational security

- Store secrets in local untracked `.env` files for development and an appropriate secret manager/environment configuration in production.
- Commit only `.env.example` with placeholders.
- Ensure `.gitignore` excludes `.env`, private keys, credentials, dumps, and local data.
- Use non-root containers where practical.
- Pin and review dependencies.
- Restrict database network exposure.
- Configure backup, monitoring, and incident response.
- Require explicit approval before production changes or destructive operations.

## 7. Threat scenarios to test

- Customer attempts to access admin API.
- Customer attempts to view another customer's order.
- Customer submits a manipulated price or discount.
- Concurrent checkouts compete for the final stock unit.
- Forged or replayed payment callback.
- Payment amount or currency does not match order.
- Malicious or oversized image upload.
- Brute-force login or OTP attempts.
- SQL injection and stored/reflected XSS attempts.
- CSRF where relevant.
