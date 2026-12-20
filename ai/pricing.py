"""USD per million tokens (input, output). Cache writes cost 1.25x input, cache reads 0.1x input."""
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-opus-5": (5.00, 25.00),
    "qwen": (0.0, 0.0),  # local model: free
}


def cost_usd(model: str, usage: dict) -> float | None:
    price = next((p for k, p in sorted(PRICES.items(), key=lambda kv: -len(kv[0])) if (model or "").startswith(k)), None)
    if not price or not usage:
        return None
    pin, pout = price
    total = (usage.get("input_tokens", 0) * pin
             + usage.get("cache_creation_input_tokens", 0) * pin * 1.25
             + usage.get("cache_read_input_tokens", 0) * pin * 0.1
             + usage.get("output_tokens", 0) * pout)
    return round(total / 1_000_000, 6)
