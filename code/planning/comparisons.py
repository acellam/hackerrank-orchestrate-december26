from datetime import date, timedelta
from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Dict, List, Optional, Sequence, Tuple

from evidence.cutoff import validate_as_of


def _descriptions(values: List[str], name: str) -> None:
    if not values or any(not isinstance(value, str) or not value.strip() for value in values):
        raise ValueError("{} must contain nonempty descriptions".format(name))


def _amount(value: Decimal, name: str) -> None:
    if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
        raise ValueError("{} must be a nonnegative finite Decimal".format(name))


def _sum_amounts(values: Sequence[Decimal]) -> Decimal:
    lowest_exponent = min(value.as_tuple().exponent for value in values)
    highest_digit = max(value.adjusted() for value in values)
    with localcontext() as context:
        context.prec = max(1, highest_digit - lowest_exponent + len(str(len(values))) + 1)
        return sum(values, Decimal(0))


def propose_comparison(
    arms: Tuple[str, str],
    varied: List[str],
    held_fixed: List[str],
    decision_rule: str,
    budget_usd: Decimal,
    rollout_allocations_usd: Sequence[Decimal],
    as_of: date,
    arm_costs_usd: Optional[Tuple[Decimal, Decimal]] = None,
    setup_fee_usd: Optional[Decimal] = None,
    result_use_by: Optional[date] = None,
    test_start: Optional[date] = None,
    delivery_days: Optional[int] = None,
    reporting_days: Optional[int] = None,
) -> Dict[str, object]:
    validate_as_of(as_of)
    if len(arms) != 2:
        raise ValueError("two comparison arms are required")
    _descriptions(list(arms), "arms")
    if arms[0].strip() == arms[1].strip():
        raise ValueError("comparison arms must be distinct")
    _descriptions(varied, "varied")
    _descriptions(held_fixed, "held_fixed")
    if not isinstance(decision_rule, str) or not decision_rule.strip():
        raise ValueError("decision_rule must not be empty")
    _amount(budget_usd, "budget_usd")
    for allocation in rollout_allocations_usd:
        _amount(allocation, "rollout allocation")
    available_for_test_usd = _sum_amounts(
        [budget_usd]
        + [allocation.copy_negate() for allocation in rollout_allocations_usd]
    )
    if available_for_test_usd < 0:
        raise ValueError("rollout allocations exceed budget")
    if arm_costs_usd is not None:
        if len(arm_costs_usd) != 2:
            raise ValueError("two arm costs are required")
        for cost in arm_costs_usd:
            _amount(cost, "arm cost")
    if setup_fee_usd is not None:
        _amount(setup_fee_usd, "setup_fee_usd")

    comparison: Dict[str, object] = {
        "status": "proposed",
        "comparison_id": None,
        "arms": list(arms),
        "varied": list(varied),
        "held_fixed": list(held_fixed),
        "decision_rule": decision_rule,
    }
    if arm_costs_usd is not None or setup_fee_usd is not None:
        estimate = None
        fits_budget = None
        if arm_costs_usd is not None and setup_fee_usd is not None:
            estimate = _sum_amounts((*arm_costs_usd, setup_fee_usd))
            exact_cost = sum((Fraction(value) for value in arm_costs_usd), Fraction(0))
            exact_cost += Fraction(setup_fee_usd)
            fits_budget = exact_cost <= Fraction(available_for_test_usd)
        comparison.update({
            "estimated_arm_costs_usd": list(arm_costs_usd) if arm_costs_usd else None,
            "setup_fee_usd": setup_fee_usd,
            "estimated_cost_usd": estimate,
            "available_for_test_usd": available_for_test_usd,
            "fits_budget": fits_budget,
        })

    for name, value in (("delivery_days", delivery_days), ("reporting_days", reporting_days)):
        if value is not None and (
            not isinstance(value, int) or isinstance(value, bool) or value < 0
        ):
            raise ValueError("{} must be a nonnegative integer".format(name))
    if test_start is not None:
        validate_as_of(test_start)
        if test_start < as_of:
            raise ValueError("test_start must not precede the cutoff")
    if result_use_by is not None:
        validate_as_of(result_use_by)
        fits_deadline = False if result_use_by < as_of else None
        result_date = None
        if test_start is not None and delivery_days is not None and reporting_days is not None:
            result_date = test_start + timedelta(days=delivery_days + reporting_days)
            fits_deadline = result_date <= result_use_by
        comparison.update({
            "test_start": test_start.isoformat() if test_start else None,
            "delivery_days": delivery_days,
            "reporting_days": reporting_days,
            "estimated_result_date": result_date.isoformat() if result_date else None,
            "result_use_by": result_use_by.isoformat(),
            "fits_deadline": fits_deadline,
        })
    return comparison
