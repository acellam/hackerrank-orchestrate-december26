from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, Optional, Tuple

from agent.tools import CaseEvidenceTools
from evidence.ledger import EvidenceReference
from metrics.funnel import compute_funnel_metrics_from_records
from metrics.secondary import SecondaryLimitResult, evaluate_secondary_limit


@dataclass(frozen=True)
class ComparisonArmMetrics:
    """Outcome count can be a subtotal unless outcome_status is confirmed."""

    arm_id: str
    delivery_ids: Tuple[str, ...]
    spend_usd: Decimal
    confirmed_outcomes: int
    outcome_status: str
    primary_value: Optional[Decimal]
    primary_status: str
    secondary: SecondaryLimitResult


@dataclass(frozen=True)
class CompletedComparisonMetrics:
    comparison_id: str
    arms: Tuple[ComparisonArmMetrics, ComparisonArmMetrics]
    primary_difference: Optional[Decimal]
    secondary_difference_pct: Optional[Decimal]


def analyze_comparison_metrics(
    tools: CaseEvidenceTools, comparison_id: str
) -> CompletedComparisonMetrics:
    """Report observed arm metrics; do not infer causation or a recommendation."""
    if not isinstance(comparison_id, str) or not comparison_id.strip():
        raise ValueError("comparison_id must not be empty")
    evidence = tools.evidence
    request = evidence.request
    if request.objective not in ("cost_per_outcome", "max_confirmed_outcomes", "net_value"):
        raise ValueError("unsupported primary objective {!r}".format(request.objective))
    rows = [
        row for row in evidence.comparisons
        if row.comparison_id == comparison_id and row.reported_on <= request.as_of
    ]
    if not rows:
        raise LookupError("comparison was not retrieved by the request cutoff")

    arm_deliveries: Dict[str, set] = {}
    seen = set()
    for row in rows:
        if row.delivery_id in seen:
            raise ValueError("comparison assigns a delivery more than once")
        seen.add(row.delivery_id)
        arm_deliveries.setdefault(row.arm_id, set()).add(row.delivery_id)
    if len(arm_deliveries) != 2:
        raise ValueError("comparison must have two available arms")
    deliveries = {row.delivery_id: row for row in evidence.deliveries}
    if not seen.issubset(deliveries):
        raise ValueError("comparison references an unavailable delivery")

    sources = [EvidenceReference(comparison_id, "Comparison design and arm assignments")]
    arms = []
    outcome_definitions = []
    for arm_id in sorted(arm_deliveries):
        ids = tuple(sorted(arm_deliveries[arm_id]))
        selected = [deliveries[item] for item in ids]
        if len({(item.scope_id, item.ad_id) for item in selected}) != 1:
            raise ValueError("cannot pool an arm across different scopes or ads")
        metrics = compute_funnel_metrics_from_records(
            selected, evidence.outcomes, request.as_of, request.success_event
        )
        if len(metrics) != 1 or set(metrics[0].delivery_ids) != set(ids):
            raise ValueError("comparison includes delivery after the request cutoff")
        funnel = metrics[0]
        secondary = evaluate_secondary_limit(
            evidence.secondary_reports, ids, request.secondary_metric,
            request.secondary_operator, request.secondary_limit_pct, request.as_of,
        )
        primary_value = None
        primary_status = funnel.outcome_status
        if primary_status == "confirmed":
            if request.objective == "cost_per_outcome":
                primary_value = funnel.cost_per_confirmed_outcome
                if primary_value is None:
                    primary_status = "unavailable"
            elif request.objective == "max_confirmed_outcomes":
                primary_value = Decimal(funnel.confirmed_outcomes)
            else:
                primary_status = "unavailable"

        selected_reports = set(funnel.outcome_report_ids)
        qualifying_reports = [
            report for report in evidence.outcomes
            if report.report_id in selected_reports
            and report.stage == "outcome" and report.event == request.success_event
        ]
        definitions = {
            " ".join(report.measurement_definition.split()).casefold()
            if report.measurement_definition else None
            for report in qualifying_reports
        }
        if len(definitions) > 1:
            raise ValueError("cannot pool differing outcome measurement definitions")
        outcome_definitions.append(definitions)
        sources.extend(
            EvidenceReference(item, "{} delivery and spend".format(arm_id))
            for item in ids
        )
        sources.extend(
            EvidenceReference(item, "{} qualifying outcome".format(arm_id))
            for item in sorted(report.report_id for report in qualifying_reports)
        )
        sources.extend(
            EvidenceReference(item, "{} secondary metric".format(arm_id))
            for item in secondary.report_ids
        )
        arms.append(ComparisonArmMetrics(
            arm_id, ids, funnel.spend_usd, funnel.confirmed_outcomes,
            funnel.outcome_status, primary_value, primary_status, secondary,
        ))

    first, second = arms
    primary_difference = (
        second.primary_value - first.primary_value
        if first.primary_value is not None and second.primary_value is not None
        and outcome_definitions[0] == outcome_definitions[1] else None
    )
    secondary_difference = (
        second.secondary.value_pct - first.secondary.value_pct
        if first.secondary.value_pct is not None
        and second.secondary.value_pct is not None
        and first.secondary.window_days == second.secondary.window_days else None
    )
    tools.cite_many(sources)
    return CompletedComparisonMetrics(
        comparison_id, (first, second), primary_difference, secondary_difference
    )
