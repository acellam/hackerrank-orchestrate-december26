from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Dict, Iterable, List, Union


@dataclass(frozen=True)
class UsageCall:
    provider: str
    model: str
    input_tokens: int
    output_tokens: int


class UsageTracker:
    def __init__(self) -> None:
        self.calls: List[UsageCall] = []

    def record(
        self,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> None:
        if not provider.strip() or not model.strip():
            raise ValueError("provider and model must not be empty")
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("token counts must be nonnegative")
        self.calls.append(UsageCall(provider, model, input_tokens, output_tokens))


def write_usage_report(
    tracker: UsageTracker,
    request_count: int,
    path: Union[str, Path],
    cost_by_model: Dict[str, Decimal] = None,
) -> None:
    if request_count <= 0:
        raise ValueError("request_count must be positive")
    costs = cost_by_model or {}
    by_model: Dict[tuple, Dict[str, int]] = {}
    for call in tracker.calls:
        key = (call.provider, call.model)
        totals = by_model.setdefault(key, {"calls": 0, "input": 0, "output": 0})
        totals["calls"] += 1
        totals["input"] += call.input_tokens
        totals["output"] += call.output_tokens

    input_total = sum(call.input_tokens for call in tracker.calls)
    output_total = sum(call.output_tokens for call in tracker.calls)
    total_calls = len(tracker.calls)
    total_tokens = input_total + output_total
    estimated_cost = sum(
        (costs.get(model, Decimal("0")) for model in {
            model for _, model in by_model
        }),
        Decimal("0"),
    )

    lines = [
        "# Usage Report",
        "",
        "## Overall",
        "",
        "- Model calls: {}".format(total_calls),
        "- Input tokens: {}".format(input_total),
        "- Output tokens: {}".format(output_total),
        "- Total tokens: {}".format(total_tokens),
        "- Average tokens/request: {:.2f}".format(
            total_tokens / Decimal(request_count)
        ),
        "- Estimated cost: ${}".format(estimated_cost),
        "- Estimated cost/request: ${:.6f}".format(
            estimated_cost / Decimal(request_count)
        ),
        "",
        "## Per model",
        "",
    ]
    for (provider, model), totals in sorted(by_model.items()):
        lines.extend([
            "### {}/{}".format(provider, model),
            "",
            "- Calls: {}".format(totals["calls"]),
            "- Input tokens: {}".format(totals["input"]),
            "- Output tokens: {}".format(totals["output"]),
            "- Total tokens: {}".format(totals["input"] + totals["output"]),
            "- Estimated cost: ${}".format(costs.get(model, Decimal("0"))),
            "",
        ])
    if not by_model:
        lines.append("No model calls recorded.")
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(lines), encoding="utf-8")
