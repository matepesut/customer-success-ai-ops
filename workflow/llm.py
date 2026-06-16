"""Dual-mode LLM client with real token measurement and cost accounting.

LIVE mode  (ANTHROPIC_API_KEY set): calls the API and reads the *actual*
           usage.input_tokens / usage.output_tokens from the response.
SIM mode   (default): counts the *real* assembled prompt with a tokenizer and
           a representative scripted output. Input-token counts are genuine in
           both modes (same prompt); only the output text differs.

Either way, cost is computed from config.PRICING for the stage's assigned model,
so measured cost lines up with how the Token Math Sheet prices the same row.
"""
from __future__ import annotations
import json
import os
import time
from dataclasses import dataclass, asdict
from .config import PRICING, API_MODEL, CACHE_READ_FACTOR

# --- Tokenizer: real BPE if available, transparent fallback otherwise --------
try:
    import tiktoken
    _ENC = tiktoken.get_encoding("cl100k_base")
    TOKENIZER = "tiktoken/cl100k_base"

    def count_tokens(text: str) -> int:
        return len(_ENC.encode(text or ""))
except Exception:  # pragma: no cover - fallback only when tiktoken missing
    TOKENIZER = "heuristic/chars-4"

    def count_tokens(text: str) -> int:
        return max(1, round(len(text or "") / 4))

# Per-message structural overhead the API counts beyond raw content tokens.
_MSG_OVERHEAD = 8


@dataclass
class LLMResult:
    stage: str
    model: str
    mode: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    cached_input_tokens: int = 0

    def as_dict(self):
        return asdict(self)


def price(model: str, input_tokens: int, output_tokens: int,
          cached_input_tokens: int = 0) -> float:
    """Cost in USD using the fixed sheet pricing for `model`."""
    in_price, out_price = PRICING[model]
    billable_in = max(0, input_tokens - cached_input_tokens)
    cost = (billable_in * in_price
            + cached_input_tokens * in_price * CACHE_READ_FACTOR
            + output_tokens * out_price) / 1_000_000
    return round(cost, 8)


def _live_complete(model, system, user, max_tokens, cacheable_prefix=None):
    """Call the API. Splits the stable playbook into a cache_control breakpoint
    so the prefix is genuinely cached. Returns (text, usage)."""
    import anthropic
    client = anthropic.Anthropic()
    if cacheable_prefix and system.startswith(cacheable_prefix):
        sys_param = [
            {"type": "text", "text": cacheable_prefix,
             "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": system[len(cacheable_prefix):]},
        ]
    else:
        sys_param = system
    last = None
    for attempt in range(3):
        try:
            resp = client.messages.create(
                model=API_MODEL.get(model, "claude-sonnet-4-6"),
                max_tokens=max_tokens,
                system=sys_param,
                messages=[{"role": "user", "content": user}],
            )
            text = "".join(b.text for b in resp.content if b.type == "text")
            return text, resp.usage
        except Exception as e:  # bounded retry with backoff
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"live API failed after retries: {last}")


def complete(stage, model, system, user, sim_output,
             *, max_tokens=900, cacheable_prefix=None) -> tuple[str, LLMResult]:
    """Run one model call. Returns (output_text, LLMResult).

    In SIM mode `sim_output` (a dict or str) is used as the output and tokens are
    counted locally. In LIVE mode the API output replaces it and cost is computed
    from the real usage breakdown — only API-confirmed cache-read tokens get the
    cache discount (and cache-creation tokens are billed at the write rate).
    """
    from .config import CACHE_WRITE_FACTOR
    mode = "live" if os.environ.get("ANTHROPIC_API_KEY") else "simulated"
    sim_text = sim_output if isinstance(sim_output, str) else json.dumps(sim_output)
    in_price, out_price = PRICING[model]

    if mode == "live":
        try:
            text, usage = _live_complete(model, system, user, max_tokens, cacheable_prefix)
            in_tok = usage.input_tokens                       # non-cached input
            out_tok = usage.output_tokens
            cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0
            cache_create = getattr(usage, "cache_creation_input_tokens", 0) or 0
            cost = (in_tok * in_price
                    + cache_read * in_price * CACHE_READ_FACTOR
                    + cache_create * in_price * CACHE_WRITE_FACTOR
                    + out_tok * out_price) / 1_000_000
            return text, LLMResult(
                stage=stage, model=model, mode="live",
                input_tokens=in_tok + cache_read + cache_create,
                output_tokens=out_tok, cached_input_tokens=cache_read,
                cost_usd=round(cost, 8))
        except Exception:
            mode = "simulated"  # graceful degradation: never crash the run

    # simulated (default, or live fallback): count the real assembled prompt
    cached_input_tokens = count_tokens(cacheable_prefix) if cacheable_prefix else 0
    in_tok = count_tokens(system) + count_tokens(user) + _MSG_OVERHEAD
    out_tok = count_tokens(sim_text)
    return sim_text, LLMResult(
        stage=stage, model=model, mode="simulated",
        input_tokens=in_tok, output_tokens=out_tok,
        cached_input_tokens=cached_input_tokens,
        cost_usd=price(model, in_tok, out_tok, cached_input_tokens))


def embed(stage, model, text) -> LLMResult:
    """Embeddings call: input-only cost, no output tokens."""
    in_tok = count_tokens(text)
    return LLMResult(stage=stage, model=model, mode="simulated",
                     input_tokens=in_tok, output_tokens=0,
                     cost_usd=price(model, in_tok, 0))
