"""Corrected quantum harmonic oscillator: energies, stationary states, densities.

Repaired version of ``ai_generated_oscillator.py`` (week03_starter). The five
bugs fixed here are documented in ``week03_niloy_bugreport.md``.

Units
-----
Natural units are used throughout: hbar = m = omega = 1, so the length scale
sqrt(hbar / m omega) = 1 and the dimensionless coordinate xi = x. ``energy_levels``
still accepts explicit ``hbar`` and ``omega`` so the zero-point energy and level
spacing can be checked against arbitrary units.

The public API (``energy_levels``, ``harmonic_state``, ``main``) is deliberately
identical to the buggy script so that a single pytest suite can be pointed at
either module.
"""

import math

import matplotlib.pyplot as plt
import numpy as np
from scipy import special


def energy_levels(hbar=1.0, omega=1.0, n_levels=5):
    """Return the first ``n_levels`` energy eigenvalues E_n = hbar*omega*(n + 1/2).

    The +1/2 is the zero-point energy: the n=0 state cannot sit at the bottom of
    the well without violating the uncertainty principle, so E_0 = hbar*omega/2.
    Griffiths (3rd ed.), Eq. 2.62.
    """
    n = np.arange(n_levels)
    return hbar * omega * (n + 0.5)


def harmonic_state(n, x):
    """Return the normalized stationary state psi_n(x) in natural units.

    psi_n(x) = (1/pi)**(1/4) * (1 / sqrt(2**n * n!)) * H_n(x) * exp(-x**2 / 2)

    where H_n is the *physicists'* Hermite polynomial (``scipy.special.eval_hermite``),
    not the probabilists' He_n (``scipy.special.hermitenorm``). The prefactor is
    fixed by the requirement that the integral of |psi_n|**2 over all x equals 1.
    Griffiths (3rd ed.), Eq. 2.86.
    """
    if n < 0:
        raise ValueError("quantum number n must be a non-negative integer")

    x = np.asarray(x, dtype=float)
    herm = special.eval_hermite(n, x)
    norm = np.pi ** (-0.25) / np.sqrt(2.0**n * math.factorial(n))
    return norm * np.exp(-(x**2) / 2.0) * herm


def probability_density(n, x):
    """Return the Born probability density |psi_n(x)|**2.

    This is the physically observable quantity -- the position-space probability
    per unit length. It is non-negative everywhere and integrates to 1, neither
    of which is true of psi_n itself.
    """
    return np.abs(harmonic_state(n, x)) ** 2


def main(n_levels=5, x_min=-5.0, x_max=5.0, n_points=600):
    """Print the first ``n_levels`` energies and plot their probability densities."""
    x = np.linspace(x_min, x_max, n_points)
    densities = np.array([probability_density(n, x) for n in range(n_levels)])

    energies = energy_levels(n_levels=n_levels)
    print(f"First {n_levels} E_n (hbar = omega = 1):", energies)

    fig, ax = plt.subplots(figsize=(8, 5))
    for n, rho in enumerate(densities):
        ax.plot(x, rho, label=f"n={n}")
    ax.set_title("Quantum harmonic oscillator: probability densities")
    ax.set_xlabel("x  (natural units)")
    ax.set_ylabel(r"$|\psi_n(x)|^2$")
    ax.legend()
    fig.tight_layout()
    return fig


if __name__ == "__main__":
    main()
    plt.show()
