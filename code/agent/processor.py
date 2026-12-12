from collections import defaultdict
from decimal import Decimal, ROUND_DOWN
from typing import Dict, Iterable, List, Tuple

from agent.completed_comparisons import analyze_comparison_metrics
from agent.tools import CaseEvidenceTools, load_case_evidence
from data_access.request_loader import RequestRecord
from evidence.ledger import EvidenceReference
from metrics.funnel import compute_funnel_metrics_from_records
from metrics.secondary import evaluate_secondary_limit
from output.writer import OutputRecord


def _latest_limit(limits, field: str):
    candidates = [item for item in limits if getattr(item, field) is not None]
    if not candidates:
        return None
    latest = max((item.effective_on, item.reported_on) for item in candidates)
    selected = [item for item in candidates if (item.effective_on, item.reported_on) == latest]
    return selected[0] if len(selected) == 1 else None


def _metric_object(request, funnel, secondary):
    if request.objective == "cost_per_outcome":
        primary_name = "cost_per_outcome"
        primary_value = funnel.cost_per_confirmed_outcome
        primary_status = funnel.outcome_status
    elif request.objective == "max_confirmed_outcomes":
        primary_name = "max_confirmed_outcomes"
        primary_value = Decimal(funnel.confirmed_outcomes)
        primary_status = funnel.outcome_status
    else:
        primary_name = "net_value"
        primary_value = None
        primary_status = "unavailable"
    if primary_status == "confirmed" and primary_value is None:
        primary_status = "unavailable"
    if primary_status in ("pending", "unavailable"):
        primary_value = None
    secondary_value = secondary.value_pct
    return {
        "ad_variant_id": funnel.ad_id,
        "scope": {"scope_id": funnel.scope_id},
        "primary": {
            "name": primary_name,
            "value": primary_value,
            "unit": "USD" if request.objective == "cost_per_outcome" else (
                "count" if request.objective == "max_confirmed_outcomes" else "USD"
            ),
            "status": primary_status,
        },
        "secondary": {
            "name": secondary.metric,
            "value": secondary_value,
            "unit": "percent",
            "status": secondary.status,
            "operator": secondary.operator,
            "limit": secondary.limit_pct,
            "meets_limit": secondary.meets_limit,
        },
    }


def process_request(request: RequestRecord) -> OutputRecord:
    evidence = load_case_evidence(request)
    tools = CaseEvidenceTools(evidence)
    campaign_ads = {ad.ad_id: ad for ad in evidence.ads if ad.ad_source == "campaign"}
    eligible_scopes = {scope.scope_id: scope for scope in evidence.scopes if scope.eligible}

    funnel_metrics = [
        item for item in compute_funnel_metrics_from_records(
            evidence.deliveries, evidence.outcomes, request.as_of, request.success_event
        )
        if item.ad_id in campaign_ads and item.scope_id in eligible_scopes
    ]
    candidates = []
    metric_objects = []
    limits_by_key = defaultdict(list)
    for limit in evidence.limits:
        limits_by_key[(limit.scope_id, limit.ad_id)].append(limit)

    for funnel in funnel_metrics:
        secondary = evaluate_secondary_limit(
            evidence.secondary_reports,
            funnel.delivery_ids,
            request.secondary_metric,
            request.secondary_operator,
            request.secondary_limit_pct,
            request.as_of,
        )
        metric_objects.append(_metric_object(request, funnel, secondary))
        if funnel.outcome_status != "confirmed" or funnel.confirmed_outcomes <= 0:
            continue
        if secondary.meets_limit is not True:
            continue
        if request.objective == "cost_per_outcome":
            rank = funnel.cost_per_confirmed_outcome
            if rank is None:
                continue
        elif request.objective == "max_confirmed_outcomes":
            rank = -Decimal(funnel.confirmed_outcomes)
        else:
            unit_value = request.outcome_value_usd or Decimal("0")
            incentive = request.incentive_cost_usd or Decimal("0")
            rank = -(Decimal(funnel.confirmed_outcomes) * (unit_value - incentive) - funnel.spend_usd)
        candidates.append((rank, funnel, secondary))

    remaining = request.budget_usd
    scope_remaining = {
        scope_id: (
            scope.max_spend_usd if scope.max_spend_usd is not None
            else request.budget_usd
        )
        for scope_id, scope in eligible_scopes.items()
    }
    allocations = []
    seen = set()
    for _, funnel, _ in sorted(candidates, key=lambda item: item[0]):
        key = (funnel.scope_id, funnel.ad_id)
        if key in seen:
            continue
        seen.add(key)
        if remaining <= 0:
            break
        cap = scope_remaining[funnel.scope_id]
        ad_limit = _latest_limit(limits_by_key[key], "max_spend_usd")
        if ad_limit is not None:
            cap = min(cap, ad_limit.max_spend_usd or cap)
        amount = min(remaining, cap)
        if amount <= 0:
            continue
        amount = amount.quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        if amount <= 0:
            continue
        allocations.append({
            "ad_variant_id": funnel.ad_id,
            "scope": {"scope_id": funnel.scope_id},
            "allocation_usd": amount,
        })
        remaining -= amount
        scope_remaining[funnel.scope_id] -= amount

    creative_recommendations = []
    comparisons = []
    evidence_refs = []
    tools.cite(request.case_id, "Available rollout budget and request objective")
    tools.cite(
        evidence.brief.campaign_id,
        "Campaign brief goal and audience",
    )

    for allocation in allocations:
        ad = campaign_ads[allocation["ad_variant_id"]]
        scope_id = allocation["scope"]["scope_id"]
        scope = eligible_scopes[scope_id]
        tools.cite(ad.ad_id, "Funded campaign creative")
        tools.cite(scope.scope_id, "Eligible placement")
        if ad.cta:
            creative_recommendations.append({
                "ad_variant_id": ad.ad_id,
                "element": "call to action",
                "proposed_change": "Keep the CTA \"{}\" because it is attached to the funded placement.".format(ad.cta),
                "reference": ad.cta,
            })

    comparison_ids = sorted({
        row.comparison_id for row in evidence.comparisons
        if row.reported_on <= request.as_of
    })
    for comparison_id in comparison_ids:
        try:
            result = analyze_comparison_metrics(tools, comparison_id)
        except (LookupError, ValueError):
            continue
        first, second = result.arms
        comparisons.append({
            "status": "analyzed",
            "comparison_id": comparison_id,
            "arms": [first.arm_id, second.arm_id],
            "varied": ["recorded comparison arms"],
            "held_fixed": ["audience", "placement", "offer", "creative factors recorded in the comparison"],
            "finding": "Arm {} had {} confirmed outcomes and arm {} had {}; secondary values were {} and {}.".format(
                first.arm_id, first.confirmed_outcomes, second.arm_id,
                second.confirmed_outcomes,
                first.secondary.value_pct if first.secondary.value_pct is not None else "pending",
                second.secondary.value_pct if second.secondary.value_pct is not None else "pending",
            ),
        })

    for segment in evidence.video_segments:
        ad = campaign_ads.get(next(
            (delivery.ad_id for delivery in evidence.deliveries
             if delivery.delivery_id == segment.delivery_id),
            "",
        ))
        if ad is not None:
            creative_recommendations.append({
                "ad_variant_id": ad.ad_id,
                "element": "video segment",
                "proposed_change": "Inspect this segment when refining the opening or CTA.",
                "reference": "{:02d}:{:02d}–{:02d}:{:02d}".format(
                    segment.segment_start_ms // 60000,
                    (segment.segment_start_ms // 1000) % 60,
                    segment.segment_end_ms // 60000,
                    (segment.segment_end_ms // 1000) % 60,
                ),
            })
            tools.cite(segment.segment_report_id, "Video segment engagement window")

    for funnel in funnel_metrics:
        tools.cite_many([
            EvidenceReference(item, "Historical delivery for {} in {}".format(funnel.ad_id, funnel.scope_id))
            for item in funnel.delivery_ids
        ])
    evidence_refs = tools.evidence_refs()

    rationale = (
        "Allocate {} within the eligible scopes toward {} confirmed outcomes "
        "where the secondary metric is {:.2f}% or better than the {:.2f}% limit."
    ).format(
        request.budget_usd,
        request.success_event,
        request.secondary_limit_pct,
        request.secondary_limit_pct,
    )
    if not allocations:
        rationale = (
            "Leave the budget unallocated because no eligible placement has "
            "confirmed qualifying outcomes and a confirmed passing secondary metric."
        )
    return OutputRecord(
        case_id=request.case_id,
        allocations=allocations,
        unallocated_budget_usd=remaining,
        decision_metrics=metric_objects,
        creative_recommendations=creative_recommendations,
        comparisons=comparisons,
        evidence_refs=evidence_refs,
        rationale=rationale,
    )
