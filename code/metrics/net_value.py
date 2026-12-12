from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class NetValue:
    confirmed_outcomes: int
    contribution_per_unit_usd: Decimal
    incentive_per_unit_usd: Decimal
    spend_usd: Decimal
    contribution_usd: Decimal
    net_value_usd: Decimal


def calculate_net_value(
    confirmed_outcomes: int,
    contribution_per_unit_usd: Decimal,
    incentive_per_unit_usd: Decimal,
    spend_usd: Decimal,
) -> NetValue:
    """Use zero incentive when signed contribution already includes it."""
    if (
        not isinstance(confirmed_outcomes, int)
        or isinstance(confirmed_outcomes, bool)
        or confirmed_outcomes < 0
    ):
        raise ValueError("confirmed_outcomes must be a nonnegative integer")
    for name, value in (
        ("contribution_per_unit_usd", contribution_per_unit_usd),
        ("incentive_per_unit_usd", incentive_per_unit_usd),
        ("spend_usd", spend_usd),
    ):
        if not isinstance(value, Decimal) or not value.is_finite():
            raise ValueError("{} must be a finite Decimal".format(name))
    if incentive_per_unit_usd < 0 or spend_usd < 0:
        raise ValueError("incentive and spend must be nonnegative")

    contribution = confirmed_outcomes * (
        contribution_per_unit_usd - incentive_per_unit_usd
    )
    return NetValue(
        confirmed_outcomes=confirmed_outcomes,
        contribution_per_unit_usd=contribution_per_unit_usd,
        incentive_per_unit_usd=incentive_per_unit_usd,
        spend_usd=spend_usd,
        contribution_usd=contribution,
        net_value_usd=contribution - spend_usd,
    )
