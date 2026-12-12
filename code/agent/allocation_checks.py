from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, Iterable, List, Optional, Tuple

from agent.tools import CaseEvidenceTools
from data_access.ad_limits_accessor import AdLimitRecord
from data_access.secondary_accessor import SecondaryReport
from evidence.ledger import EvidenceReference
from metrics.funnel import compute_funnel_metrics_from_records
from metrics.secondary import evaluate_secondary_limit
from planning.money import sum_amounts


@dataclass(frozen=True)
class ProposedAllocation:
    ad_id: str
    scope_id: str
    amount_usd: Decimal
    projected_capacity_units: Optional[int] = None


@dataclass(frozen=True)
class CheckedAllocations:
    allocations: Tuple[ProposedAllocation, ...]
    unallocated_budget_usd: Decimal


def _latest_limit(
    limits: Iterable[AdLimitRecord], field: str
) -> Optional[AdLimitRecord]:
    candidates = [limit for limit in limits if getattr(limit, field) is not None]
    if not candidates:
        return None
    latest = max((limit.effective_on, limit.reported_on) for limit in candidates)
    selected = [
        limit for limit in candidates
        if (limit.effective_on, limit.reported_on) == latest
    ]
    if len(selected) != 1:
        raise ValueError("ambiguous ad-limit revisions")
    return selected[0]


def check_supported_allocations(
    tools: CaseEvidenceTools, proposed: Iterable[ProposedAllocation]
) -> CheckedAllocations:
    """Check caller-selected placements and declared capacity projections, not rank them."""
    evidence = tools.evidence
    request = evidence.request
    allocations = tuple(proposed)
    scopes = {scope.scope_id: scope for scope in evidence.scopes}
    ads = {ad.ad_id: ad for ad in evidence.ads}
    if (
        not isinstance(request.budget_usd, Decimal)
        or not request.budget_usd.is_finite()
        or request.budget_usd < 0
    ):
        raise ValueError("request budget must be a nonnegative finite Decimal")
    by_scope: Dict[str, List[Decimal]] = defaultdict(list)
    limits: Dict[Tuple[str, str], List[AdLimitRecord]] = defaultdict(list)
    for limit in evidence.limits:
        if limit.effective_on <= request.as_of and limit.reported_on <= request.as_of:
            limits[(limit.scope_id, limit.ad_id)].append(limit)

    seen = set()
    sources = [EvidenceReference(request.case_id, "Available rollout budget")]
    for allocation in allocations:
        key = (allocation.scope_id, allocation.ad_id)
        if key in seen:
            raise ValueError("duplicate ad and scope allocation")
        seen.add(key)
        scope = scopes.get(allocation.scope_id)
        ad = ads.get(allocation.ad_id)
        if scope is None or not scope.eligible:
            raise ValueError("allocation scope is not eligible for this case")
        if ad is None or ad.ad_source != "campaign":
            raise ValueError("allocation ad is not a campaign ad")
        if (
            not isinstance(allocation.amount_usd, Decimal)
            or not allocation.amount_usd.is_finite()
            or allocation.amount_usd <= 0
        ):
            raise ValueError("allocation amount must be a positive finite Decimal")
        units = allocation.projected_capacity_units
        if units is not None and (
            not isinstance(units, int) or isinstance(units, bool) or units < 0
        ):
            raise ValueError("projected capacity must be a nonnegative integer")
        by_scope[allocation.scope_id].append(allocation.amount_usd)
        amount_limit = _latest_limit(limits[key], "max_spend_usd")
        capacity_limit = _latest_limit(limits[key], "remaining_capacity")
        if amount_limit is not None:
            if amount_limit.max_spend_usd is None or allocation.amount_usd > amount_limit.max_spend_usd:
                raise ValueError("allocation exceeds ad spend limit")
            sources.append(EvidenceReference(amount_limit.limit_id, "Ad spend limit"))
        if capacity_limit is not None:
            capacity = capacity_limit.remaining_capacity
            if capacity is None or capacity <= 0:
                raise ValueError("ad has no remaining capacity")
            if units is None:
                raise ValueError("projected capacity units are required")
            if units > capacity:
                raise ValueError("projected capacity exceeds ad limit")
            sources.append(EvidenceReference(capacity_limit.limit_id, "Ad capacity limit"))
        sources.extend((
            EvidenceReference(scope.scope_id, "Eligible placement and scope limit"),
            EvidenceReference(ad.ad_id, "Campaign ad"),
        ))

    remaining = sum_amounts(
        [request.budget_usd] + [item.amount_usd.copy_negate() for item in allocations]
    )
    if remaining < 0:
        raise ValueError("allocations exceed the request budget")
    for scope_id, amounts in by_scope.items():
        scope_cap = scopes[scope_id].max_spend_usd
        if scope_cap is not None and sum_amounts(amounts) > scope_cap:
            raise ValueError("allocations exceed the scope spend limit")

    metrics = compute_funnel_metrics_from_records(
        (
            delivery for delivery in evidence.deliveries
            if (delivery.scope_id, delivery.ad_id) in seen
        ),
        evidence.outcomes,
        request.as_of,
        request.success_event,
    )
    metrics_by_key = {(item.scope_id, item.ad_id): item for item in metrics}
    reports_by_delivery: Dict[str, List[SecondaryReport]] = defaultdict(list)
    for report in evidence.secondary_reports:
        reports_by_delivery[report.delivery_id].append(report)
    outcome_by_id = {report.report_id: report for report in evidence.outcomes}
    for allocation in allocations:
        funnel = metrics_by_key.get((allocation.scope_id, allocation.ad_id))
        if funnel is None or funnel.outcome_status != "confirmed":
            raise ValueError("allocation lacks complete qualifying outcome evidence")
        if funnel.confirmed_outcomes == 0:
            raise ValueError("allocation has no confirmed qualifying outcomes")
        reports = [
            report for delivery_id in funnel.delivery_ids
            for report in reports_by_delivery[delivery_id]
        ]
        secondary = evaluate_secondary_limit(
            reports, funnel.delivery_ids, request.secondary_metric,
            request.secondary_operator, request.secondary_limit_pct, request.as_of,
        )
        if secondary.meets_limit is not True:
            raise ValueError("allocation lacks a confirmed passing secondary metric")
        sources.extend(
            EvidenceReference(item, "Historical delivery for funded placement")
            for item in funnel.delivery_ids
        )
        sources.extend(
            EvidenceReference(report_id, "Historical qualifying outcome")
            for report_id in funnel.outcome_report_ids
            if outcome_by_id[report_id].stage == "outcome"
            and outcome_by_id[report_id].event == request.success_event
        )
        sources.extend(
            EvidenceReference(item, "Passing secondary metric")
            for item in secondary.report_ids
        )
    tools.cite_many(sources)
    return CheckedAllocations(allocations, remaining)
