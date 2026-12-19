"""Check family resampling with integer counts. No RNG, hidden goals or score imports."""

from collections import Counter
from fractions import Fraction


def exact_interval(weights):
    """The input is twice each individual family effect, always an integer."""
    n = len(weights)
    if not n or any(type(x) is not int or abs(x) > 2 for x in weights):
        raise ValueError("Expected a nonempty list of integer half-points")
    distribution = Counter({0: 1})
    steps = Counter(weights)
    for _ in range(n):
        updated = Counter()
        for s, ways in distribution.items():
            for x, count in steps.items():
                updated[s + x] += ways * count
        distribution = updated
    if sum(distribution.values()) != n**n:
        raise ArithmeticError("Missing ordered draws")

    def percentile(q):
        running = 0
        for s, ways in sorted(distribution.items()):
            running += ways
            if running * q.denominator >= q.numerator * n**n:
                return Fraction(s, 2 * n)
        raise AssertionError("Empty distribution")

    return [percentile(q) for q in (Fraction(1, 40), Fraction(39, 40))]
