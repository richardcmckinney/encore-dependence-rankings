"""Reproduce synthetic analytical examples in the biodiversity manuscript."""

import json
from fractions import Fraction


def check(actual, expected, description):
    if actual != expected:
        raise AssertionError(f"{description}: expected {expected}, received {actual}")
    return str(actual)


def tilted_covariance_example():
    portfolio_payoffs = (0, 1, 2)
    asset_payoffs = (1, 11, 0)
    state_count = len(portfolio_payoffs)
    mean_portfolio = Fraction(sum(portfolio_payoffs), state_count)
    mean_asset = Fraction(sum(asset_payoffs), state_count)
    payoff_products = tuple(s * v for s, v in zip(portfolio_payoffs, asset_payoffs))
    joint_mean = Fraction(sum(payoff_products), state_count)
    covariance = joint_mean - mean_portfolio * mean_asset

    # At a = log(2), exp(-a S) = (1/2)**S. Equal prior masses cancel.
    weights = tuple(Fraction(1, 2) ** payoff for payoff in portfolio_payoffs)
    normalizing_constant = sum(weights)

    def tilted_mean(payoffs):
        return sum(weight * value for weight, value in zip(weights, payoffs)) / normalizing_constant

    tilted_asset_mean = tilted_mean(asset_payoffs)
    tilted_covariance = tilted_mean(payoff_products) - tilted_mean(portfolio_payoffs) * tilted_asset_mean
    return {
        "ordinary_covariance": check(covariance, Fraction(-1, 3), "Ordinary covariance"),
        "tilted_covariance_at_log_2": check(tilted_covariance, Fraction(50, 49), "Tilted covariance"),
        "prior_asset_mean": check(mean_asset, 4, "Prior asset mean"),
        "tilted_asset_mean": check(tilted_asset_mean, Fraction(26, 7), "Tilted asset mean"),
        "marginal_discount": check(mean_asset - tilted_asset_mean, Fraction(2, 7), "Finite-ambiguity discount"),
    }


def correlated_service_example():
    def variance(exposures, correlation):
        first, second = exposures
        return first**2 + second**2 + 2 * correlation * first * second

    concentrated = (1, 0)
    dispersed = (Fraction(3, 5), Fraction(3, 5))
    return {
        "concentrated_independent": check(variance(concentrated, 0), 1, "Concentrated variance under independence"),
        "dispersed_independent": check(variance(dispersed, 0), Fraction(18, 25), "Dispersed variance under independence"),
        "concentrated_correlated": check(variance(concentrated, Fraction(1, 2)), 1, "Concentrated correlated variance"),
        "dispersed_correlated": check(variance(dispersed, Fraction(1, 2)), Fraction(27, 25), "Dispersed correlated variance"),
    }


def mapping_feedback_example():
    # With both damping rates and diffusion variances equal to one, and both
    # cross-feedback coefficients equal to c, the Lyapunov equations are
    # P_ee = P_cc = 1/2 + c P_ec and 2 P_ec = c(P_ee + P_cc).
    coupling = Fraction(1, 2)
    uncoupled_diagonal = Fraction(1, 2)
    coupled_diagonal = uncoupled_diagonal / (1 - coupling**2)
    coupled_off_diagonal = coupling * coupled_diagonal
    check(-2 * coupled_diagonal + 2 * coupling * coupled_off_diagonal + 1, 0, "Lyapunov diagonal residual")
    check(2 * coupling * coupled_diagonal - 2 * coupled_off_diagonal, 0, "Lyapunov off-diagonal residual")

    uncoupled_variance = 2 * uncoupled_diagonal
    aligned_variance = 2 * (coupled_diagonal + coupled_off_diagonal)
    opposed_variance = 2 * (coupled_diagonal - coupled_off_diagonal)

    # Terminal payoff is b + zeta (ell^T X_T)**2, with Var(zeta), a, and the
    # discount factor equal to one. Stationarity gives v = b + zeta Var(ell^T X_T).
    def ambiguity_discount(ecological_variance):
        return ecological_variance**2 / 2

    return {
        "uncoupled_ecological_variance": check(uncoupled_variance, 1, "Uncoupled variance"),
        "aligned_ecological_variance": check(aligned_variance, 2, "Aligned variance"),
        "opposed_ecological_variance": check(opposed_variance, Fraction(2, 3), "Opposed variance"),
        "uncoupled_mapping_discount": check(ambiguity_discount(uncoupled_variance), Fraction(1, 2), "Uncoupled ambiguity discount"),
        "aligned_mapping_discount": check(ambiguity_discount(aligned_variance), 2, "Aligned ambiguity discount"),
        "opposed_mapping_discount": check(ambiguity_discount(opposed_variance), Fraction(2, 9), "Opposed ambiguity discount"),
    }


def singular_gaussian_information_example():
    # xi = (Z, Z, U), with Z and U independent standard normals, has a rank-two
    # covariance. The signal Y = Z + noise has variance two with independent
    # unit-variance Gaussian noise. Conditional variance contracts for Z only.
    signal_variance = 2
    covariance_z_signal = 1
    covariance_u_signal = 0
    prior_variance = 1
    ambiguity = 1

    z_reduction = Fraction(covariance_z_signal**2, signal_variance)
    u_reduction = Fraction(covariance_u_signal**2, signal_variance)
    prior_q = -Fraction(ambiguity * prior_variance, 2)
    adverse_signal = -1
    posterior_z_mean = Fraction(covariance_z_signal * adverse_signal, signal_variance)
    posterior_z_q = posterior_z_mean - Fraction(ambiguity, 2) * (prior_variance - z_reduction)
    return {
        "aligned_prior_variance": check(prior_variance, 1, "Signal-aligned prior variance"),
        "aligned_posterior_variance": check(prior_variance - z_reduction, Fraction(1, 2), "Signal-aligned posterior variance"),
        "orthogonal_posterior_variance": check(prior_variance - u_reduction, 1, "Orthogonal posterior variance"),
        "aligned_discount_reduction": check(Fraction(ambiguity, 2) * z_reduction, Fraction(1, 4), "Signal-aligned discount reduction"),
        "orthogonal_discount_reduction": check(Fraction(ambiguity, 2) * u_reduction, 0, "Orthogonal discount reduction"),
        "prior_certainty_equivalent": check(prior_q, Fraction(-1, 2), "Prior certainty equivalent"),
        "adverse_posterior_certainty_equivalent": check(posterior_z_q, Fraction(-3, 4), "Adverse posterior certainty equivalent"),
    }


def tracking_example():
    # For kappa = 3, sigma = 1, and h = 1, values of h/s equal to 9/4 and 4
    # give square roots of 15/4 and 5 in the rationalized steady-state formula.
    kappa = 3
    lower_signal_ratio = Fraction(9, 4)
    higher_signal_ratio = 4
    lower_root = 1 / (kappa + Fraction(15, 4))
    higher_root = Fraction(1, kappa + 5)
    lower_residual = 1 - 2 * kappa * lower_root - (lower_signal_ratio * lower_root) ** 2
    higher_residual = 1 - 2 * kappa * higher_root - (higher_signal_ratio * higher_root) ** 2
    check(lower_residual, 0, "Lower-precision Riccati residual")
    check(higher_residual, 0, "Higher-precision Riccati residual")
    return {
        "lower_precision_steady_state_variance": check(lower_root, Fraction(4, 27), "Lower-precision variance"),
        "higher_precision_steady_state_variance": check(higher_root, Fraction(1, 8), "Higher-precision variance"),
    }


def disclosure_marginal_example():
    # Omega = J = I, w = (1, 1), H = (1, -2) and measurement variance R = 1.
    signal = (1, -2)
    weights = (1, 1)
    total_signal_variance = sum(x**2 for x in signal) + 1
    overlap = sum(x * w for x, w in zip(signal, weights))
    portfolio_gain = Fraction(overlap**2, 2 * total_signal_variance)
    first_marginal_discount = weights[0] - Fraction(signal[0] * overlap, total_signal_variance)
    slope = Fraction(overlap, total_signal_variance)
    return {
        "unit_aversion_total_change_y_plus_one": check(portfolio_gain + slope, Fraction(-1, 12), "Positive signal"),
        "unit_aversion_total_change_y_minus_one": check(portfolio_gain - slope, Fraction(1, 4), "Negative signal"),
        "portfolio_discount_reduction_per_unit_a": check(portfolio_gain, Fraction(1, 12), "Portfolio discount reduction"),
        "asset_one_new_marginal_discount_per_unit_a": check(first_marginal_discount, Fraction(7, 6), "First marginal discount"),
    }


def state_signal_example():
    # F(X; theta) = theta X^2, where X takes 0 and 2 with equal probabilities.
    # A state-only signal reveals X and leaves the mapping distribution fixed.
    loadings = [x**2 for x in (0, 2)]
    prior_squared = Fraction(sum(loadings), len(loadings))**2
    posterior_mean_square = Fraction(sum(v**2 for v in loadings), len(loadings))
    return {
        "prior_squared_loading": check(prior_squared, 4, "Prior squared loading"),
        "expected_posterior_squared_loading": check(posterior_mean_square, 8, "Posterior squared loading"),
    }


if __name__ == "__main__":
    results = {
        "tilted_covariance": tilted_covariance_example(),
        "correlated_service_reversal": correlated_service_example(),
        "mapping_feedback": mapping_feedback_example(),
        "disclosure_marginal": disclosure_marginal_example(),
        "singular_gaussian_information": singular_gaussian_information_example(),
        "finite_precision_tracking": tracking_example(),
        "state_signal": state_signal_example(),
    }
    print(json.dumps(results, indent=2, sort_keys=True))
