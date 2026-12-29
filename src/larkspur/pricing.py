"""Model prices, USD per 1M tokens: (input, cached input, output).

Source: https://developers.openai.com/api/docs/pricing, read 2026-12-21. Standard tier, context <= 272K.
Batch and Flex are half of Standard.
Claude (comparison evals only): https://platform.claude.com/docs/en/about-claude/pricing, read 2026-12-29.
Haiku 5.5 is the price for prompts up to 100K tokens; ours are about 1K. Check the page again before a paid run; update CHECKED if prices change.
"""

CHECKED = "2026-12-21"          # OpenAI
CHECKED_CLAUDE = "2026-12-29"

PRICES_USD = {
    "gpt-6-luna": (0.10, 0.01, 0.50),
    "gpt-6.1-terra": (1.00, 0.05, 5.00),
    "gpt-6.2-sol": (2.00, 0.10, 10.00),
    "gpt-6.3-astra": (8.00, 0.40, 40.00),
    "claude-haiku-5-5": (0.10, 0.01, 0.50),
    "claude-sonnet-5-6": (2.00, 0.10, 10.00),
    "claude-opus-5-6": (4.00, 0.20, 20.00),
    "text-embedding-3-small": (0.02, 0.02, 0.0),
    "mock": (0.0, 0.0, 0.0),
}

# The breaker counts EUR at 1 USD = 1 EUR unless told otherwise. While the euro is worth more than the
# dollar this overstates EUR spend, so the cap trips early, never late.
USD_TO_EUR = 1.0


def cost_eur(model: str, input_tokens: int, cached_input_tokens: int, output_tokens: int,
             *, batch: bool = False, usd_to_eur: float = USD_TO_EUR) -> float:
    if model not in PRICES_USD:
        raise KeyError(f"no price for {model!r}; add it to pricing.py from the official page")
    p_in, p_cached, p_out = PRICES_USD[model]
    uncached = max(0, input_tokens - cached_input_tokens)
    usd = (uncached * p_in + cached_input_tokens * p_cached + output_tokens * p_out) / 1e6
    return usd * (0.5 if batch else 1.0) * usd_to_eur
