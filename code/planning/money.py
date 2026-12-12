from decimal import Decimal, localcontext
from typing import Sequence


def sum_amounts(values: Sequence[Decimal]) -> Decimal:
    lowest_exponent = min(value.as_tuple().exponent for value in values)
    highest_digit = max(value.adjusted() for value in values)
    with localcontext() as context:
        context.prec = max(1, highest_digit - lowest_exponent + len(str(len(values))) + 1)
        return sum(values, Decimal(0))
