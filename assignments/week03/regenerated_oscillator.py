"""regenerated_oscillator.py

One-dimensional quantum harmonic oscillator in natural units (hbar = m = omega = 1).
Uses scipy.special.hermite (probabilists' — actually physicists' via eval_hermite)
and scipy.special.factorial for normalization.

scipy functions used:
  - scipy.special.eval_hermite(n, x): evaluates the nth physicist's Hermite
    polynomial H_n(x). Confirmed present in scipy.special.
  - scipy.special.factorial(n): computes n! for the normalization prefactor.
"""

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.special import eval_hermite, factorial


def energy_levels(hbar=1.0, omega=1.0, n_levels=5) -> np.ndarray:
    """Return the first n_levels energy eigenvalues E_n = hbar*omega*(n + 1/2)."""
    n = np.arange(n_levels)
    return hbar * omega * (n + 0.5)


def harmonic_state(n, x) -> np.ndarray:
    """Return psi_n(x) normalized in natural units (hbar = m = omega = 1).

    psi_n(x) = (1/sqrt(2^n * n! * sqrt(pi))) * H_n(x) * exp(-x^2/2)

    where H_n is the physicist's Hermite polynomial evaluated via
    scipy.special.eval_hermite.
    """
    x = np.asarray(x, dtype=float)
    prefactor = 1.0 / np.sqrt(2.0**n * float(factorial(n)) * np.sqrt(np.pi))
    return prefactor * eval_hermite(n, x) * np.exp(-x**2 / 2.0)


def probability_density(n, x) -> np.ndarray:
    """Return |psi_n(x)|^2, the probability density for the nth eigenstate."""
    psi = harmonic_state(n, x)
    return np.abs(psi) ** 2


def main():
    """Plot the probability densities |psi_n(x)|^2 for n = 0..4."""
    x = np.linspace(-6.0, 6.0, 1000)
    fig, ax = plt.subplots()
    for n in range(5):
        ax.plot(x, probability_density(n, x), label=f"n={n}")
    ax.set_xlabel("x")
    ax.set_ylabel(r"$|\psi_n(x)|^2$")
    ax.set_title("QHO probability densities (natural units)")
    ax.legend()
    return fig


if __name__ == "__main__":
    main()
    plt.show()
