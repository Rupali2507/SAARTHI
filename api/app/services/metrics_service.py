"""Latency and cost numbers.

Every API request is timed by the middleware. Later phases call record_call() around each
speech, OCR or LLM call, so the cost and latency report is built from data, not guessed.
"""

import math
from collections import defaultdict

from sqlmodel import Session, select

from api.app.models import CallMetric

# Estimated price in US dollars per 1,000 tokens (input, output).
# Everything runs on free tiers, so these start at zero. If a paid model is ever used,
# put its real price here and the reports will pick it up.
TOKEN_PRICES: dict[str, tuple[float, float]] = {
    "openai/gpt-oss-20b": (0.00017, 0.00036),  # USD per 1,000 tokens (in, out)
}


def estimate_cost(name: str, tokens_in: int | None, tokens_out: int | None) -> float:
    price_in, price_out = TOKEN_PRICES.get(name, (0.0, 0.0))
    return ((tokens_in or 0) * price_in + (tokens_out or 0) * price_out) / 1000


def record_call(
    session: Session,
    *,
    kind: str,
    name: str,
    duration_ms: float,
    task_session_id: int | None = None,
    input_size: int = 0,
    tokens_in: int | None = None,
    tokens_out: int | None = None,
    status_code: int | None = None,
) -> CallMetric:
    """Save one timed call. The cost is estimated from the token price table."""
    metric = CallMetric(
        task_session_id=task_session_id,
        kind=kind,
        name=name,
        duration_ms=round(duration_ms, 2),
        input_size=input_size,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost_usd=estimate_cost(name, tokens_in, tokens_out),
        status_code=status_code,
    )
    session.add(metric)
    session.commit()
    return metric


def percentile(values: list[float], fraction: float) -> float:
    """The value below which `fraction` of the numbers fall (0.95 = 95th percentile)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    position = max(math.ceil(fraction * len(ordered)) - 1, 0)
    return ordered[position]


def summarise(session: Session, task_session_id: int | None = None) -> dict:
    """Totals for one task session, or for everything when no session is given."""
    query = select(CallMetric)
    if task_session_id is not None:
        query = query.where(CallMetric.task_session_id == task_session_id)
    rows = session.exec(query).all()

    groups: dict[tuple[str, str], list[CallMetric]] = defaultdict(list)
    for row in rows:
        groups[(row.kind, row.name)].append(row)

    calls = []
    for (kind, name), items in sorted(groups.items()):
        durations = [item.duration_ms for item in items]
        calls.append(
            {
                "kind": kind,
                "name": name,
                "count": len(items),
                "avg_ms": round(sum(durations) / len(durations), 2),
                "p95_ms": round(percentile(durations, 0.95), 2),
                "max_ms": round(max(durations), 2),
                "tokens_in": sum(item.tokens_in or 0 for item in items),
                "tokens_out": sum(item.tokens_out or 0 for item in items),
                "cost_usd": round(sum(item.cost_usd for item in items), 6),
            }
        )

    all_durations = [row.duration_ms for row in rows]
    return {
        "task_session_id": task_session_id,
        "total_calls": len(rows),
        "total_duration_ms": round(sum(all_durations), 2),
        "p95_ms": round(percentile(all_durations, 0.95), 2),
        "total_cost_usd": round(sum(row.cost_usd for row in rows), 6),
        "calls": calls,
    }
