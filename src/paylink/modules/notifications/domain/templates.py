"""Plain message-template data, grouped by language."""

MESSAGE_TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "PAYMENT_COMPLETED": "Payment {reference} for EGP {amount} completed.",
        "PAYMENT_FAILED": "Payment {reference} for EGP {amount} failed: {reason}",
    }
}
