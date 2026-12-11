"""Recalculate specified examples in Sections 3.1–3.3 and Appendix A.3."""

from fractions import Fraction
import json
import math


def moments(values, weights):
    mean = sum(value * weight for value, weight in zip(values, weights))
    variance = sum((value - mean) ** 2 * weight for value, weight in zip(values, weights))
    return mean, variance


def covariance_extrema(x, y, lower, upper):
    center = (lower + upper) / 2
    radius = (upper - lower) / 2
    dot = sum(i * j for i, j in zip(x, y))
    product = math.hypot(*x) * math.hypot(*y)
    return [center * dot - radius * product, center * dot + radius * product]


def exact_discount(values, weights):
    mean, _ = moments(values, weights)
    return mean + math.log(sum(float(p) * math.exp(-float(v)) for v, p in zip(values, weights)))


def ces(inputs, power):
    return (sum(x ** power for x in inputs) / len(inputs)) ** (1 / power)


def calculate():
    equal_weights = [Fraction(1, 2)] * 2
    first = [Fraction(10)] * 2
    second = [1 + theta / 2 for theta in [Fraction(-1), Fraction(1)]]
    physical_sensitivities = [list(map(float, first)), list(map(float, second))]
    mapping_variances = [float(moments(v, equal_weights)[1]) for v in [first, second]]
    assert all(a > b for a, b in zip(first, second))
    assert mapping_variances == [0.0, 0.25]

    x, y = (1, 0), (3, 4)
    bounds = {str(upper): covariance_extrema(x, y, 1, upper) for upper in (3, 4, 5)}
    assert bounds == {'3': [1, 11], '4': [0, 15], '5': [-1, 19]}
    lower, upper = bounds['5']
    total_values = [10 - upper / 2, 10 - lower / 2]
    assert total_values == [0.5, 10.5]

    laws = [
        ([Fraction(-1), Fraction(1)], equal_weights),
        ([Fraction(-2), Fraction(1, 2)], [Fraction(1, 5), Fraction(4, 5)]),
    ]
    assert all(moments(values, weights) == (0, 1) for values, weights in laws)
    discounts = [exact_discount(values, weights) for values, weights in laws]
    assert [round(d, 3) for d in discounts] == [0.434, 0.674]

    ces_levels = {str(power): [ces(i, power) for i in [(1, 4), (2, 2)]] for power in (-1, 1)}
    assert ces_levels == {'-1': [1.6, 2.0], '1': [2.5, 2.0]}
    return {
        'physical_sensitivities_by_mapping': physical_sensitivities,
        'variances_across_mapping_means': mapping_variances,
        'standalone_variance_intervals_by_upper_eigenvalue': bounds,
        'total_ce_interval_at_upper_bound_5_and_mean_gap_10': total_values,
        'nongaussian_discounts_at_unit_aversion': [round(d, 10) for d in discounts],
        'ces_outputs_by_power': ces_levels,
    }


if __name__ == '__main__':
    print(json.dumps(calculate(), indent=2, sort_keys=True))
