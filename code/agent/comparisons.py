from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Dict, Optional, Sequence, Tuple

from agent.tools import CaseEvidenceTools
from evidence.ledger import EvidenceReference
from planning.comparisons import propose_comparison


@dataclass(frozen=True)
class ProposedTest:
    arms: Tuple[str, str]
    varied: Tuple[str, ...]
    held_fixed: Tuple[str, ...]
    decision_rule: str
    sources: Tuple[EvidenceReference, ...]
    arm_costs_usd: Optional[Tuple[Decimal, Decimal]] = None
    setup_fee_usd: Optional[Decimal] = None
    result_use_by: Optional[date] = None
    test_start: Optional[date] = None
    delivery_days: Optional[int] = None
    reporting_days: Optional[int] = None


def propose_case_test(
    tools: CaseEvidenceTools,
    test: ProposedTest,
    rollout_allocations_usd: Sequence[Decimal],
) -> Dict[str, object]:
    """Link a caller-authored test to retrieved evidence and the case budget."""
    if not test.sources:
        raise ValueError("a proposed test requires supporting evidence")
    request = tools.evidence.request
    proposal = propose_comparison(
        test.arms, list(test.varied), list(test.held_fixed), test.decision_rule,
        request.budget_usd, rollout_allocations_usd, request.as_of,
        arm_costs_usd=test.arm_costs_usd,
        setup_fee_usd=test.setup_fee_usd,
        result_use_by=test.result_use_by,
        test_start=test.test_start,
        delivery_days=test.delivery_days,
        reporting_days=test.reporting_days,
    )
    tools.cite_many(test.sources)
    return proposal
