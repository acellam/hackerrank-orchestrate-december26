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


@dataclass(frozen=True)
class ReservationValue:
    projected_outcomes: int
    value: NetValue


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


def project_reservation_value(
    historical_outcomes: int,
    historical_spend_usd: Decimal,
    reservation_price_usd: Decimal,
    contribution_per_unit_usd: Decimal,
    incentive_per_unit_usd: Decimal,
) -> ReservationValue:
    """Project from complete, confirmed history; eligibility is checked separately."""
    if (
        not isinstance(historical_outcomes, int)
        or isinstance(historical_outcomes, bool)
        or historical_outcomes < 0
    ):
        raise ValueError("historical_outcomes must be a nonnegative integer")
    if (
        not isinstance(historical_spend_usd, Decimal)
        or not historical_spend_usd.is_finite()
        or historical_spend_usd <= 0
    ):
        raise ValueError("historical_spend_usd must be a positive finite Decimal")
    if (
        not isinstance(reservation_price_usd, Decimal)
        or not reservation_price_usd.is_finite()
        or reservation_price_usd < 0
    ):
        raise ValueError("reservation_price_usd must be a nonnegative finite Decimal")

    price_num, price_den = reservation_price_usd.as_integer_ratio()
    spend_num, spend_den = historical_spend_usd.as_integer_ratio()
    projected = historical_outcomes * price_num * spend_den // (price_den * spend_num)
    return ReservationValue(
        projected_outcomes=projected,
        value=calculate_net_value(
            projected,
            contribution_per_unit_usd,
            incentive_per_unit_usd,
            reservation_price_usd,
        ),
    )
