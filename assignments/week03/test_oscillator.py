"""Physics-first test suite for the quantum harmonic oscillator script.

Every test here is written against a *physical* property of the oscillator --
zero-point energy, level spacing, unit normalization, node count, orthogonality,
non-negativity of a probability density -- rather than against the implementation.
That is what lets the same seven tests be pointed at three different modules.

Which module is tested is chosen by the ``QHO_MODULE`` environment variable:

    QHO_MODULE=ai_generated_oscillator          pytest -v   # as delivered -> all fail
    QHO_MODULE=ai_generated_oscillator_apifixed pytest -v   # crash only   -> 9 fail
    QHO_MODULE=oscillator_fixed                 pytest -v   # fully repaired -> all pass

Default is ``oscillator_fixed``.

Units: hbar = m = omega = 1 throughout, matching both modules.
"""

import importlib
import os

import matplotlib
import numpy as np
import pytest
from scipy.integrate import simpson

matplotlib.use("Agg")  # headless: no window is opened when main() is called
import matplotlib.pyplot as plt  # noqa: E402  (must follow the backend selection)

MODULE_NAME = os.environ.get("QHO_MODULE", "oscillator_fixed")
qho = importlib.import_module(MODULE_NAME)

N_LEVELS = 5

# Quadrature grid for all integral-valued tests. It runs well past the classical
# turning point of the n=4 state (x_tp = sqrt(2*E_4) = 3.0) so that the Gaussian
# tails are captured; Simpson's rule on 40001 points is accurate to ~1e-12 here.
X_INT = np.linspace(-12.0, 12.0, 40001)


def _density(n, x):
    """|psi_n(x)|**2 computed from whichever module is under test."""
    return np.abs(qho.harmonic_state(n, x)) ** 2


# --------------------------------------------------------------------------- #
# Test 1 -- energies
# --------------------------------------------------------------------------- #
def test_zero_point_energy_and_level_spacing():
    """Checks E_n = hbar*omega*(n + 1/2): a non-zero ground state and uniform rungs.

    Two distinct physical facts are asserted. First, E_0 = hbar*omega/2 rather than
    zero: a particle localized at the bottom of the well with zero momentum would
    violate the uncertainty principle, so the oscillator has irreducible zero-point
    motion. Second, consecutive levels are separated by exactly hbar*omega, which is
    what makes the oscillator spectrum a ladder and underlies the photon picture of
    the quantized field. Griffiths (3rd ed.), Eq. 2.62.
    """
    hbar, omega = 1.0, 1.0
    energies = np.asarray(qho.energy_levels(hbar=hbar, omega=omega, n_levels=N_LEVELS))

    assert energies.shape == (N_LEVELS,), "expected exactly N_LEVELS eigenvalues"
    assert energies[0] == pytest.approx(0.5 * hbar * omega), (
        "ground state energy must be hbar*omega/2, not 0 -- zero-point energy is "
        "required by the uncertainty principle"
    )
    spacings = np.diff(energies)
    assert spacings == pytest.approx(np.full(N_LEVELS - 1, hbar * omega)), (
        "level spacing must be uniform and equal to hbar*omega"
    )


# --------------------------------------------------------------------------- #
# Test 2 -- ground state closed form
# --------------------------------------------------------------------------- #
def test_ground_state_matches_analytic_gaussian():
    """Checks psi_0(x) equals the exact Gaussian pi**(-1/4) * exp(-x**2 / 2).

    The oscillator ground state is the one wavefunction whose closed form involves
    no special function at all, so it pins down the overall normalization constant
    independently of the Hermite polynomial machinery. Getting the prefactor wrong
    here means every Born probability derived from the model is scaled incorrectly.
    Griffiths (3rd ed.), Eq. 2.60.
    """
    x = np.linspace(-6.0, 6.0, 1201)
    expected = np.pi ** (-0.25) * np.exp(-(x**2) / 2.0)
    obtained = np.asarray(qho.harmonic_state(0, x), dtype=float)

    assert obtained == pytest.approx(expected, rel=1e-10, abs=1e-12), (
        "psi_0 must equal pi**(-1/4) * exp(-x**2/2); a mismatch indicates a wrong "
        "normalization prefactor or a wrong Hermite convention"
    )


# --------------------------------------------------------------------------- #
# Test 3 -- normalization
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("n", range(N_LEVELS))
def test_states_are_unit_normalized(n):
    """Checks that the integral of |psi_n|**2 over all x equals 1 for n = 0..4.

    Born's rule interprets |psi|**2 as a probability density, which is meaningful
    only if the total probability of finding the particle somewhere is exactly one.
    An unnormalized state still has the right shape and the right nodes, so this
    error is invisible to the eye on a plot -- only the integral catches it.
    Griffiths (3rd ed.), Eq. 1.20.
    """
    total = simpson(_density(n, X_INT), x=X_INT)
    assert total == pytest.approx(1.0, abs=1e-8), (
        f"state n={n} integrates to {total}, not 1; |psi|**2 cannot be read as a "
        "probability density unless this holds"
    )


# --------------------------------------------------------------------------- #
# Test 4 -- node count
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("n", range(N_LEVELS))
def test_node_count_matches_quantum_number(n):
    """Checks that psi_n has exactly n interior zeros (the oscillation theorem).

    For a one-dimensional bound-state problem the nth excited state crosses zero
    exactly n times, so counting sign changes is a direct read-out of which state
    an array actually represents. This is the test that catches an off-by-one in
    the indexing of the state list: a curve labelled n=0 that crosses zero once is
    really the first excited state. Griffiths (3rd ed.), Sec. 2.3.2.
    """
    x = np.linspace(-8.0, 8.0, 20001)
    psi = np.asarray(qho.harmonic_state(n, x), dtype=float)

    # Ignore the numerically-zero Gaussian tails when counting sign changes.
    significant = np.abs(psi) > 1e-10 * np.max(np.abs(psi))
    signs = np.sign(psi[significant])
    n_nodes = int(np.count_nonzero(np.diff(signs) != 0))

    assert n_nodes == n, f"psi_{n} should have {n} nodes, found {n_nodes}"


# --------------------------------------------------------------------------- #
# Test 5 -- orthogonality
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("m,n", [(0, 1), (0, 2), (1, 3), (2, 4), (3, 4)])
def test_states_are_mutually_orthogonal(m, n):
    """Checks <psi_m|psi_n> = 0 for m != n, as required for eigenstates of H.

    The Hamiltonian is Hermitian, so eigenfunctions with distinct eigenvalues are
    orthogonal. This is what allows an arbitrary state to be expanded in the
    oscillator basis with coefficients c_n = <psi_n|Psi>; if the computed states
    are not orthogonal, any such expansion is wrong. Griffiths (3rd ed.), Eq. 2.79.
    """
    overlap = simpson(
        qho.harmonic_state(m, X_INT) * qho.harmonic_state(n, X_INT), x=X_INT
    )
    assert overlap == pytest.approx(0.0, abs=1e-8), (
        f"<psi_{m}|psi_{n}> = {overlap}, expected 0"
    )


# --------------------------------------------------------------------------- #
# Figure inspection helper
# --------------------------------------------------------------------------- #
def _plotted_lines(monkeypatch):
    """Call the module's main() headlessly and hand back the plotted Line2D objects."""
    monkeypatch.setattr(plt, "show", lambda *a, **k: None)
    plt.close("all")
    qho.main()
    return plt.gcf().axes[0].lines


# --------------------------------------------------------------------------- #
# Test 6 -- one curve per state, correctly labelled
# --------------------------------------------------------------------------- #
def test_plot_has_one_labelled_curve_per_state(monkeypatch):
    """Checks the figure carries five curves labelled n=0 through n=4.

    The oscillator has a non-degenerate ground state, so the first five levels are
    five distinct states and the figure must show five distinct curves. Silently
    dropping one leaves four curves on a figure that claims five, and -- because
    the legend is generated from list position rather than from the quantum number
    itself -- re-labels every surviving curve with the wrong n. A reader would then
    attribute the one-node first excited state to the nodeless ground state.
    Griffiths (3rd ed.), Sec. 2.3.
    """
    lines = _plotted_lines(monkeypatch)

    assert len(lines) == N_LEVELS, (
        f"figure shows {len(lines)} curves, expected {N_LEVELS}; a missing curve "
        "means a state was dropped and the remaining labels are shifted"
    )
    labels = [line.get_label() for line in lines]
    assert labels == [f"n={n}" for n in range(N_LEVELS)], (
        f"legend reads {labels}, expected n=0..n={N_LEVELS - 1}"
    )
    plt.close("all")


# --------------------------------------------------------------------------- #
# Test 7 -- the plotted quantity really is a density
# --------------------------------------------------------------------------- #
def test_plotted_quantity_is_nonnegative(monkeypatch):
    """Checks every plotted curve is non-negative, as a probability density must be.

    The y-axis promises a probability density, and |psi|**2 is non-negative
    everywhere by construction. A curve that dips below zero is therefore not a
    density at all but the amplitude psi, whose sign carries interference
    information that is destroyed by the Born rule. Plotting one while labelling
    it the other misrepresents where the particle is likely to be found: the nodes
    of psi are exactly the points of vanishing probability, and the negative lobes
    are regions of high probability drawn upside down.
    Griffiths (3rd ed.), Eq. 1.3.
    """
    lines = _plotted_lines(monkeypatch)

    for line in lines:
        y = np.asarray(line.get_ydata(), dtype=float)
        assert np.all(y >= -1e-12), (
            f"curve '{line.get_label()}' reaches {np.min(y):.3f}; a probability "
            "density cannot be negative, so psi is being plotted where |psi|**2 "
            "was promised"
        )
    plt.close("all")
