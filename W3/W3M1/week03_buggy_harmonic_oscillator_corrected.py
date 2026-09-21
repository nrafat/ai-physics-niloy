"""AI-generated style starter file with intentional bugs for homework — FIXED VERSION."""
import math
import numpy as np
import matplotlib.pyplot as plt
from scipy import special


def energy_levels(hbar=1.0, omega=1.0, n_levels=5):
    # FIX 1: added zero-point energy term (n + 0.5); E_n = hbar * omega * (n + 0.5)
    return np.array([hbar * omega * (n + 0.5) for n in range(n_levels)])


def harmonic_state(n, x):
    # FIX 3: hermite_poly does not exist in scipy.special (hallucinated API);
    #         correct call is special.hermite(n)(x) — returns a polynomial object, then evaluate it
    herm = special.hermite(n)(x)

    # FIX 4: normalization factor was missing 2**n and sqrt(pi);
    #         correct factor is 1 / sqrt(2**n * n! * sqrt(pi))
    norm = 1.0 / np.sqrt(2**n * math.factorial(n) * np.sqrt(np.pi))

    return norm * np.exp(-x**2 / 2) * herm


def main():
    x = np.linspace(-5, 5, 600)
    states = np.array([harmonic_state(n, x) for n in range(5)])

    # FIX 2: states[1:] dropped the ground state (n=0); use states[0:] to keep all 5
    states = states[0:]

    print("First five E_n:", energy_levels())
    plt.figure(figsize=(8, 5))
    for n, psi in enumerate(states):
        # FIX 5: raw psi can be negative and is not a probability density;
        #         correct quantity is np.abs(psi)**2
        plt.plot(x, np.abs(psi)**2, label=f"n={n}")
    plt.title("Quantum Harmonic Oscillator (fixed)")
    plt.xlabel("x")
    plt.ylabel("Probability density")
    plt.legend()
    plt.tight_layout()
    plt.savefig("week03_oscillator_plot.png")
    plt.show()


if __name__ == "__main__":
    main()