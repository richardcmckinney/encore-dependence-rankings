"""Exact rational checks for sharp covariance bounds, rank reversal and portfolio elicitation."""

from fractions import Fraction
import json


def dot(left, right):
    return sum(a * b for a, b in zip(left, right))


def covariance_contrast(left, matrix, right):
    return dot(left, tuple(dot(row, right) for row in matrix))


def check(description, actual, expected):
    if actual != expected:
        raise AssertionError(f"{description}: expected {expected}, received {actual}")
    return str(Fraction(actual))


def sharp_endpoints():
    # x=(1,0), y=(3,4): x'y=3 and ||x|| ||y||=5.
    # The symmetric reflection B satisfies B^2=I and maps y to (5,0).
    # Consequently the spectra of 2I +/- B are exactly {1,3}.
    x, y = (1, 0), (3, 4)
    b11, b12 = Fraction(3, 5), Fraction(4, 5)
    center, radius = 2, 1
    answers = {}
    for sign, name in ((-1, "lower"), (1, "upper")):
        matrix = ((center + sign * b11, sign * b12),
                  (sign * b12, center - sign * b11))
        check("Endpoint matrix trace", matrix[0][0] + matrix[1][1], 4)
        check("Endpoint matrix determinant", matrix[0][0] * matrix[1][1] - matrix[0][1] ** 2, 3)
        bound = center * dot(x, y) + sign * radius * 5
        answers[name] = check("Attained endpoint", covariance_contrast(x, matrix, y), bound)

    # Evaluate interior matrices at rational rotations and variances in [1,3].
    # Rational rotations from t=tan(angle/2) retain exact arithmetic.
    evaluated = 0
    grid = (Fraction(1), Fraction(3, 2), Fraction(2), Fraction(5, 2), Fraction(3))
    for t in (Fraction(i, 8) for i in range(-16, 17)):
        cosine = (1 - t**2) / (1 + t**2)
        sine = 2 * t / (1 + t**2)
        for first in grid:
            for second in grid:
                cross = (first - second) * sine * cosine
                matrix = ((first * cosine**2 + second * sine**2, cross),
                          (cross, first * sine**2 + second * cosine**2))
                contrast = covariance_contrast(x, matrix, y)
                if not 1 <= contrast <= 11:
                    raise AssertionError("Feasible contrast outside analytical interval")
                evaluated += 1
    answers["additional_matrices_checked"] = evaluated
    return answers


def financial_order_reversal():
    more_services, fewer_services = (1, 1), (1, 0)
    result = {}
    for correlation, name, expected in ((0, "independent", 2),
                                        (Fraction(-3, 4), "negatively_correlated", Fraction(1, 2))):
        covariance = ((1, correlation), (correlation, 1))
        difference = tuple(i - k for i, k in zip(more_services, fewer_services))
        total = tuple(i + k for i, k in zip(more_services, fewer_services))
        first_score = covariance_contrast(more_services, covariance, more_services)
        second_score = covariance_contrast(fewer_services, covariance, fewer_services)
        result[name] = {
            "two_service_score": check("Two-service variance", first_score, expected),
            "one_service_score": check("One-service variance", second_score, 1),
            "standalone_contrast": check("Contrast identity", covariance_contrast(difference, covariance, total),
                                         first_score - second_score),
        }
    return result


def disclosure_alignment():
    # Cov(v1,y)=1 and Cov(S_w,y)=-1 with signal variance six.
    asset_covariance = 1
    portfolio_covariance = -1
    signal_variance = 6
    return {
        "portfolio_discount_reduction_per_unit_a": check(
            "Scalar disclosure reduction", Fraction(portfolio_covariance**2, 2 * signal_variance), Fraction(1, 12)),
        "asset_marginal_discount_reduction_per_unit_a": check(
            "Marginal disclosure reduction", Fraction(asset_covariance * portfolio_covariance, signal_variance),
            Fraction(-1, 6)),
    }


def four_portfolio_elicitation():
    # C is positive definite (determinant five). A spread is an admissible direction.
    matrix = ((2, 1), (1, 3))
    mean = (7, -3)
    directions = ((1, 0), (0, 1), (1, -1))
    expected = ((-2, -1, -1), (-1, -3, 2), (-1, 2, -3))
    baselines = ((0, 0), (Fraction(3, 2), Fraction(-4, 3)), (-2, 5))
    steps = ((1, 1), (Fraction(1, 3), Fraction(5, 2)), (Fraction(-2, 3), Fraction(3, 4)))

    def value(portfolio):
        return dot(portfolio, mean) - Fraction(1, 2) * covariance_contrast(portfolio, matrix, portfolio)

    def shift(portfolio, size, direction):
        return tuple(current + size * change for current, change in zip(portfolio, direction))

    checks = 0
    for w in baselines:
        for s, t in steps:
            for i, u in enumerate(directions):
                for j, z in enumerate(directions):
                    after_u = shift(w, s, u)
                    after_z = shift(w, t, z)
                    after_both = shift(after_u, t, z)
                    contrast = (value(after_both) - value(after_u) - value(after_z) + value(w)) / (s * t)
                    check("Four elicited choices across baselines and steps", contrast, expected[i][j])
                    check("Bilinear identity", contrast, -covariance_contrast(u, matrix, z))
                    checks += 1
    return {
        "directions": directions,
        "contrast_matrix": expected,
        "baseline_and_step_combinations": len(baselines) * len(steps),
        "directional_contrasts_checked": checks,
    }


def results():
    return {
        "sharp_covariance_bounds": sharp_endpoints(),
        "componentwise_order_with_known_variances": financial_order_reversal(),
        "scalar_disclosure_alignment": disclosure_alignment(),
        "four_portfolio_elicitation": four_portfolio_elicitation(),
    }


if __name__ == "__main__":
    print(json.dumps(results(), indent=2, sort_keys=True))
