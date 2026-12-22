class PaymentNotConfigured(RuntimeError):
    pass

class PaymentGateway:
    """Safe integration boundary. Never trust a client-side success redirect."""
    def initiate(self, provider: str, order_number: str, amount_npr: int) -> dict:
        if provider not in {"esewa", "khalti"}:
            raise ValueError("Unsupported provider")
        raise PaymentNotConfigured(
            f"{provider} merchant credentials and current provider API configuration are required."
        )

    def verify_server_side(self, provider: str, transaction_reference: str, order_number: str, amount_npr: int) -> bool:
        # Implement against the provider's current official verification API before production.
        raise PaymentNotConfigured("Server-side payment verification is not configured.")
