"""Conservative, opt-in accounting for one sequential three-arm Luna comparison.

Rates are Standard global API prices checked on 2026-11-17 at
https://developers.openai.com/api/docs/models/gpt-6-luna and
https://developers.openai.com/api/docs/guides/prompt-caching.
The caller must retain one ledger across arms. This is not a restartable run store.
"""

from decimal import Decimal
import time

from common import TrialError

MODES = ("legacy", "radius3", "viewport")
CONTEXT_LIMIT = 1_050_000
OUTPUT_LIMIT = 4096
LONG_CONTEXT = 272_000
RATES = {"input": "0.10", "cached": "0.01", "write_30m": "0.125",
         "write_12h": "0.25", "output": "0.50"}


def usage_cost(usage):
    """Return a Decimal USD estimate from a response's usage dictionary.

    Args:
        usage: Provider token counts, including optional cache read/write details.
    Returns:
        Standard global API cost, conservatively pricing unspecified cache writes.
    Why:
        Reasoning is already included in output tokens. Missing cache detail must
        not be mistaken for free input or counted twice.
    """
    def count(value):
        if type(value) is not int or value < 0:
            raise TrialError("Missing or invalid token usage.")
        return value

    if not isinstance(usage, dict):
        raise TrialError("Missing token usage.")
    inputs, outputs = count(usage.get("input_tokens")), count(usage.get("output_tokens"))
    if inputs > CONTEXT_LIMIT or outputs > OUTPUT_LIMIT:
        raise TrialError("Usage exceeds the reviewed model limits.")
    details = usage.get("input_tokens_details") or {}
    cached = count(details.get("cached_tokens", 0))
    # If the provider omits cache-write counts, reserve the expensive possibility.
    written = count(details.get("cache_write_tokens", inputs - cached))
    if cached + written > inputs:
        raise TrialError("Cache counts exceed total input tokens.")
    durations = details.get("cache_write_tokens_details") or {}
    short = count(durations.get("ttl_30m_tokens", 0))
    long = count(durations.get("ttl_12h_tokens", 0))
    if short + long > written:
        raise TrialError("Cache duration counts exceed written tokens.")
    long += written - short - long
    input_multiplier = 2 if inputs > LONG_CONTEXT else 1
    output_multiplier = Decimal("1.5") if inputs > LONG_CONTEXT else Decimal(1)
    input_cost = ((inputs - cached - written) * Decimal(RATES["input"])
                  + cached * Decimal(RATES["cached"]) + short * Decimal(RATES["write_30m"])
                  + long * Decimal(RATES["write_12h"])) * input_multiplier
    return (input_cost + outputs * Decimal(RATES["output"]) * output_multiplier) / 1_000_000


class ComparisonBudget:
    """Hold a shared USD/call ledger and a separate monotonic deadline for each arm."""

    def __init__(self, *, limit_usd="5", calls_per_arm=300, seconds_per_arm=3600, clock=time.monotonic,
                 max_usd="10", max_calls=400, max_seconds=3600):
        """Initialize limits without starting an arm or making a provider request.

        Args:
            limit_usd: Combined spending ceiling as a decimal string.
            calls_per_arm: Maximum requests reserved for each mode.
            seconds_per_arm: Maximum elapsed seconds before another request may start.
            clock: Monotonic clock, replaceable in offline deadline checks.
            max_usd: Largest limit_usd this ledger accepts, as a decimal string.
            max_calls: Largest calls_per_arm this ledger accepts.
            max_seconds: Largest seconds_per_arm this ledger accepts.
        Returns:
            None. Limits outside their maxima, or invalid maxima, raise ValueError.
        Why:
            One shared ledger prevents accidentally granting each mode a fresh $5.
            The maxima are a second check against a mistyped limit. Their defaults are
            the values reviewed for the one-hour comparison arms. A longer protocol
            states its own maxima where it is defined, so raising them is a visible
            decision in that protocol and not a change to this shared default.
        """
        self.limit_usd, max_usd = Decimal(limit_usd), Decimal(max_usd)
        if (not max_usd.is_finite() or max_usd <= 0
                or type(max_calls) is not int or max_calls < 1 or not max_seconds > 0):
            raise ValueError("Invalid comparison budget maxima.")
        if (not self.limit_usd.is_finite() or not 0 < self.limit_usd <= max_usd
                or type(calls_per_arm) is not int or not 1 <= calls_per_arm <= max_calls
                or not 0 < seconds_per_arm <= max_seconds):
            raise ValueError("Invalid comparison budget limits.")
        self.calls_per_arm, self.seconds_per_arm, self.clock = calls_per_arm, seconds_per_arm, clock
        self.spent_usd = Decimal(0)
        self.pending_usd = None
        self.blocked = False
        self.calls = {}
        self.arm = None

    def begin_arm(self, mode):
        """Start a previously unused mode's deadline while retaining combined spending.

        Args:
            mode: One of legacy, radius3, or viewport.
        Returns:
            None. Invalid or repeated arms raise TrialError.
        Why:
            Restarting an interrupted arm must not silently renew its allowance.
        """
        if mode not in MODES or mode in self.calls or self.blocked or self.pending_usd is not None:
            raise TrialError("Cannot start or restart this comparison arm.")
        self.arm = mode
        self.calls[mode] = 0
        self.started = self.clock()

    def reserve(self, payload):
        """Reserve the next request's worst-case cost before any POST.

        Args:
            payload: The actual Responses API request body.
        Returns:
            None, or raises TrialError before spending can begin.
        Why:
            Full context at long-context, 12-hour cache-write rates bounds text
            and image input without trusting an approximate tokenizer. This can
            stop early with about $0.53 unused, which is preferable to overspend.
        """
        if (self.arm is None or self.blocked or self.pending_usd is not None
                or self.calls[self.arm] >= self.calls_per_arm
                or self.clock() - self.started >= self.seconds_per_arm):
            raise TrialError("Comparison call, time, or uncertainty limit reached.")
        if (payload.get("model") != "gpt-6-luna" or payload.get("max_output_tokens") != OUTPUT_LIMIT
                or payload.get("service_tier", "default") != "default"
                or any(t.get("type") != "function" for t in payload.get("tools", []))):
            raise TrialError("Request differs from reviewed model, tier, output cap, or tools.")
        worst = usage_cost({"input_tokens": CONTEXT_LIMIT, "output_tokens": OUTPUT_LIMIT})
        if self.spent_usd + worst > self.limit_usd:
            raise TrialError("Insufficient comparison budget for the next request.")
        self.pending_usd = worst
        self.calls[self.arm] += 1

    def reconcile(self, usage):
        """Replace the pending reservation with reported usage, failing closed if invalid.

        Args:
            usage: Response token usage, or None after an uncertain response.
        Returns:
            None. Uncertain usage retains the full reservation and blocks all arms.
        Why:
            A lost response can still be billable and must not trigger a fresh run.
        """
        if self.pending_usd is None:
            raise TrialError("No pending request to reconcile.")
        try:
            cost = usage_cost(usage)
        except (TrialError, AttributeError, TypeError):
            self.spent_usd += self.pending_usd
            self.pending_usd = None
            self.blocked = True
            raise TrialError("Uncertain provider usage. Reservation retained and comparison stopped.") from None
        self.spent_usd += cost
        self.pending_usd = None

    def snapshot(self):
        """Return JSON-safe accounting for trace evidence, including unresolved reservations."""
        return {"limit_usd": str(self.limit_usd), "spent_usd": str(self.spent_usd),
                "pending_usd": None if self.pending_usd is None else str(self.pending_usd),
                "blocked": self.blocked, "calls": dict(self.calls), "arm": self.arm}
