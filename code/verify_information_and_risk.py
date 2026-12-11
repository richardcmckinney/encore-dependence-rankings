"""Validate finite probability, normal-risk and fixed-diagonal covariance demonstrations."""
from fractions import Fraction
from itertools import product
import json
from math import exp, isclose, log, sqrt


def ce(values, probabilities, aversion):
    return -log(sum(p * exp(-aversion * v) for v, p in zip(values, probabilities))) / aversion


def close(left, right):
    if not isclose(left, right, rel_tol=1e-12, abs_tol=1e-12):
        raise AssertionError(f"{left} differs from {right}")


def risk_checks():
    # Two equally plausible mappings set a fixed position's conditional mean.
    means = (0.5, 1.5)
    probabilities = (0.5, 0.5)
    ambiguity, risk, physical_variance = 1.0, 0.75, 2.0
    common_adjustment = risk * physical_variance / 2
    conditional_ces = [v - common_adjustment for v in means]
    linear = ce(means, probabilities, ambiguity)
    nested = ce(conditional_ces, probabilities, ambiguity)
    close(linear - nested, common_adjustment)
    close(sum(p * v for p, v in zip(probabilities, means)) - linear,
          sum(p * v for p, v in zip(probabilities, conditional_ces)) - nested)
    # The same variance alone cannot establish an exact normal-risk adjustment.
    laws = (((-1., 1.), (.5, .5)), ((-2., .5), (.2, .8)))
    discounts = []
    for outcomes, probs in laws:
        close(sum(x * p for x, p in zip(outcomes, probs)), 0)
        close(sum(x * x * p for x, p in zip(outcomes, probs)), 1)
        discounts.append(-ce(outcomes, probs, risk))
    assert discounts[1] > discounts[0]
    return {"normal_mapping_independent_risk_penalty": common_adjustment,
            "matched_variance_nonnormal_penalties": [round(v, 10) for v in discounts]}


def information_checks():
    # At a fixed position, use a binary signal with likelihoods 3/4 and 1/4.
    prior = (Fraction(1, 2), Fraction(1, 2))
    likelihood = ((Fraction(3, 4), Fraction(1, 4)), (Fraction(1, 4), Fraction(3, 4)))
    values = (0.0, 2.0)
    aversion = 1.0
    posterior_ces = []
    signal_probabilities = []
    for y in range(2):
        marginal = sum(prior[t] * likelihood[t][y] for t in range(2))
        posterior = [prior[t] * likelihood[t][y] / marginal for t in range(2)]
        posterior_ces.append(ce(values, posterior, aversion))
        signal_probabilities.append(marginal)
    prior_ce = ce(values, prior, aversion)
    close(ce(posterior_ces, signal_probabilities, aversion), prior_ce)
    mean_post = sum(p * v for p, v in zip(signal_probabilities, posterior_ces))
    assert mean_post > prior_ce and min(posterior_ces) < prior_ce < max(posterior_ces)
    # Scalar Gaussian forecast with prior variance 1, H=1, noise variance 1.
    # The posterior variance is 1/2 and the variance of its realized mean is 1/2.
    gaussian_prior = -aversion / 2
    gaussian_mean_post = -aversion / 4
    close(gaussian_mean_post - aversion * 0.5 / 2, gaussian_prior)
    return {"prior_ce_binary_model": round(prior_ce, 10),
            "ce_of_posterior_ces": round(ce(posterior_ces, signal_probabilities, aversion), 10),
            "arithmetic_mean_posterior_ce": round(mean_post, 10),
            "gaussian_expected_posterior_ce_gain": gaussian_mean_post - gaussian_prior}


def design_checks():
    # For x=(1,0), y=(3,4), a correlation matrix has contrast 3+4*rho.
    # Its eigenvalues lie in [1/2,3/2] exactly for |rho|<=1/2.
    free = (3 - 0.5 * sqrt(3**2 + 4**2), 3 + 0.5 * sqrt(3**2 + 4**2))
    fixed = (3 - 4 * 0.5, 3 + 4 * 0.5)
    assert free == (0.5, 5.5) and fixed == (1, 5)
    # Error variance from four independently repeated CE elicitations. Take independent
    # centered unit-variance binary errors, and nonzero steps 1/2 and 2/3.
    step_product = Fraction(1, 2) * Fraction(2, 3)
    errors = [(e4 - e3 - e2 + e1) / step_product for e1, e2, e3, e4 in product((-1, 1), repeat=4)]
    assert sum(errors) == 0
    variance = sum(v**2 for v in errors) / len(errors)
    assert variance == 4 / step_product**2
    return {"free_covariance_interval": list(free), "unit_diagonal_interval": list(fixed),
            "normalized_contrast_error_variance_for_product_one_third": int(variance)}


if __name__ == "__main__":
    print(json.dumps({"conditional_risk": risk_checks(), "disclosure": information_checks(),
                      "fixed_diagonal_and_elicitation": design_checks()}, indent=2, sort_keys=True))
