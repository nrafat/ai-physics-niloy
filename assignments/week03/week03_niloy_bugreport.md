# Week 3 Bug Report — `ai_generated_oscillator.py`

**Course:** PHYS 7440 — Generative AI in Physics Research
**Assignment 3:** Bug Hunt and Test-Driven Repair
**File under test:** `week03_starter/ai_generated_oscillator.py`
**Generating model (per assignment):** `claude-3-5-sonnet-20241022`
**Generating prompt (per assignment):** *"Write a Python script that computes and plots
the first five energy levels and wavefunctions of the quantum harmonic oscillator using
numpy and scipy."*

All equation numbers cite Griffiths & Schroeter, *Introduction to Quantum Mechanics*,
3rd ed., Chapter 1 and Chapter 2 (Secs. 2.3–2.4).

---

## 1. Observations before any repair

The script was run unmodified under Python 3.12.3 and the output captured to
`run_original.txt`:

```
Traceback (most recent call last):
  File ".../assignments/week03/ai_generated_oscillator.py", line 36, in <module>
    main()
  File ".../assignments/week03/ai_generated_oscillator.py", line 20, in main
    states = np.array([harmonic_state(n, x) for n in range(5)])
  File ".../assignments/week03/ai_generated_oscillator.py", line 13, in harmonic_state
    herm = special.hermite_poly(n, x)  # BUG 3
AttributeError: module 'scipy.special' has no attribute 'hermite_poly'. Did you mean: 'hermitenorm'?
```

**Recorded output values: none.** Execution terminates inside the first call to
`harmonic_state`, which occurs before the `print` on line 23 and before any plotting
call. No energies are printed and no figure is produced.

Three observations that shaped the rest of this report:

1. **Only one of the five bugs is self-announcing.** The traceback reports a single
   defect, at line 13. The remaining four produce no error, no warning, and no
   diagnostic of any kind. They are invisible to the interpreter because they are
   errors of physics, not of syntax or typing.

2. **The interpreter's own suggestion is a trap.** Python's `AttributeError` offers
   `hermitenorm` as the nearest attribute. `scipy.special.hermitenorm` returns the
   *probabilists'* Hermite polynomial He_n, which satisfies a different differential
   equation and differs from the physicists' H_n by a scaling of the argument:
   He_n(x) = 2^(-n/2) H_n(x/sqrt(2)). Accepting the suggestion would silence the
   crash while substituting the wrong special function — converting a loud failure
   into a quiet one. The correct replacement is `eval_hermite`.

3. **Repairing the crash alone is not repair.** To test this, a variant file
   `ai_generated_oscillator_apifixed.py` was produced in which line 13 — and only
   line 13 — was corrected. That file runs to completion with no error, prints five
   energies, and draws a five-curve figure that looks superficially plausible. It
   still fails 9 of the 19 test cases in `test_oscillator.py`. This variant is an
   intermediate diagnostic artifact, not a deliverable.

---

## 2. Bug entries

### Bug 1 — missing zero-point energy

| | |
|---|---|
| **Location** | `ai_generated_oscillator.py`, line 9, in `energy_levels()` |
| **Category** | wrong physics formula |

**What the AI produced**

```python
return np.array([hbar * omega * n for n in range(n_levels)])  # BUG 1
```

**Why it is wrong**

This returns `[0, 1, 2, 3, 4] * hbar*omega`, placing the ground state at exactly zero
energy. A harmonic oscillator cannot have E = 0: that state would be simultaneously at
rest (Δp = 0) and localized at the potential minimum (Δx = 0), violating
Δx·Δp ≥ ħ/2. The true ground state energy ħω/2 is the minimum permitted by the
uncertainty principle, and it is physically observable — it is why liquid helium does
not solidify under its own vapour pressure at any temperature, and it sets the
zero-point contribution to the vacuum energy of each field mode. The bug preserves the
*spacing* ħω, so a spectroscopic transition energy would still come out right, which is
precisely what makes the error easy to overlook: only absolute energies are affected.

**Correct code**

```python
n = np.arange(n_levels)
return hbar * omega * (n + 0.5)
```

**Citation** — Griffiths, Eq. 2.62: `E_n = (n + 1/2) ħω`, n = 0, 1, 2, …

---

### Bug 2 — ground state discarded by slicing

| | |
|---|---|
| **Location** | `ai_generated_oscillator.py`, line 21, in `main()` |
| **Category** | off-by-one error |

**What the AI produced**

```python
states = np.array([harmonic_state(n, x) for n in range(5)])
states = states[1:]  # BUG 2
```

**Why it is wrong**

Line 20 correctly builds all five states for n = 0…4; line 21 then deletes the first
row, leaving four. The likely origin is an implicit assumption that quantum numbers
start at 1, as they do for the infinite square well in Griffiths Sec. 2.2 — but the
oscillator ladder starts at n = 0, and n = 0 is the ground state, the single most
important state in the set. Two consequences follow. The figure shows four curves while
the title and the assignment both claim five. Worse, the plotting loop on line 25
re-derives the quantum number from list position via `enumerate`, so after the slice
every curve is mislabelled by one: the curve annotated `n=0` is the nodeless-looking
label on a state that actually has one node, and a reader would conclude the ground
state has a node at the origin — the opposite of the truth, since the oscillator ground
state is a nodeless Gaussian.

**Correct code**

```python
states = np.array([harmonic_state(n, x) for n in range(n_levels)])
# no slice; n is carried explicitly into the plot label
```

**Citation** — Griffiths, Sec. 2.3 and Eq. 2.62: the oscillator spectrum is indexed
from n = 0. Node structure: Sec. 2.3.2.

---

### Bug 3 — hallucinated SciPy function

| | |
|---|---|
| **Location** | `ai_generated_oscillator.py`, line 13, in `harmonic_state()` |
| **Category** | hallucinated API |

**What the AI produced**

```python
herm = special.hermite_poly(n, x)  # BUG 3
```

**Why it is wrong**

`scipy.special.hermite_poly` does not exist and never has. The name is plausible —
it follows SciPy's own naming conventions and reads like a sibling of `hermite` and
`hermitenorm` — which is characteristic of this failure mode: the model emits a token
sequence with high likelihood under the naming patterns of the library rather than one
verified against the library's actual namespace. SciPy offers two relevant real
functions, and the distinction is physical rather than cosmetic. `eval_hermite(n, x)`
returns the physicists' H_n, which is the polynomial appearing in the oscillator
eigenfunctions and satisfies y'' − 2xy' + 2ny = 0. `hermitenorm(n)` returns the
probabilists' He_n, which is orthogonal with respect to the weight e^(−x²/2) rather
than e^(−x²) and is related by He_n(x) = 2^(−n/2) H_n(x/√2). Substituting He_n for
H_n would give states with the right node count but the wrong widths, the wrong
normalization, and no error message.

**Correct code**

```python
herm = special.eval_hermite(n, x)
```

**Citation** — Griffiths, Eq. 2.85 and Table 2.1 (the first several H_n). The
oscillator wavefunctions are built from the physicists' Hermite polynomials.

---

### Bug 4 — incorrect normalization constant

| | |
|---|---|
| **Location** | `ai_generated_oscillator.py`, line 14, in `harmonic_state()` |
| **Category** | incorrect normalization |

**What the AI produced**

```python
norm = 1.0 / np.sqrt(math.factorial(n))  # BUG 4
```

**Why it is wrong**

The correct prefactor in natural units (ħ = m = ω = 1) is
π^(−1/4) / sqrt(2^n · n!). Two distinct factors are missing. The `2^n` arises from the
orthogonality integral of the physicists' Hermite polynomials,
∫ H_m H_n e^(−x²) dx = 2^n n! √π δ_mn, and its omission makes the error grow rapidly
with n — by n = 4 the states are too large by a factor of 4. The π^(−1/4) is missing
for every state including the ground state, so even n = 0 is unnormalized: as written,
∫|ψ_0|² dx = √π ≈ 1.772 rather than 1.

The physical consequence is that |ψ|² cannot be read as a probability density at all.
Born's rule requires total probability 1; a state normalized to 1.772 assigns 77%
excess probability to finding the particle *somewhere*. Any expectation value computed
from these states — ⟨x²⟩, ⟨H⟩, a transition matrix element — is wrong by the
corresponding factor. Critically, this error is invisible on a plot: the curves have
exactly the right shape, the right symmetry, and the right nodes, and only differ by a
vertical scale factor that the eye has no reference against. Only the integral detects
it.

**Correct code**

```python
norm = np.pi ** (-0.25) / np.sqrt(2.0**n * math.factorial(n))
```

**Citation** — Griffiths, Eq. 2.85:
`ψ_n(x) = (mω/πħ)^(1/4) · (1/sqrt(2^n n!)) · H_n(ξ) · e^(−ξ²/2)`, ξ = sqrt(mω/ħ)·x.
Normalization condition: Eq. 1.20.

---

### Bug 5 — amplitude plotted, density claimed

| | |
|---|---|
| **Location** | `ai_generated_oscillator.py`, line 26 (with the axis label on line 29) |
| **Category** | wrong output quantity |

**What the AI produced**

```python
plt.plot(x, psi, label=f"n={n}")  # BUG 5
...
plt.ylabel("Probability density")
```

**Why it is wrong**

The quantity plotted is the amplitude ψ_n, but the y-axis declares it a probability
density. These are different objects and the difference is not presentational. A
probability density is |ψ|², which is non-negative everywhere by construction; ψ itself
is negative over roughly half its domain for every excited state. The figure therefore
shows a "probability density" that goes negative — an impossible object. The
sign of ψ is not noise: it is the relative phase that produces interference when states
are superposed, and it is exactly what the Born rule discards. Reading the plot as
drawn, the negative lobes of ψ_1 would be interpreted as regions the particle avoids,
when in fact they are regions of *high* probability rendered upside down. The zeros are
the only feature that survives the confusion intact, since ψ = 0 and |ψ|² = 0 coincide.

**Correct code**

```python
def probability_density(n, x):
    return np.abs(harmonic_state(n, x)) ** 2

...
ax.plot(x, probability_density(n, x), label=f"n={n}")
ax.set_ylabel(r"$|\psi_n(x)|^2$")
```

**Citation** — Griffiths, Eq. 1.3: |Ψ(x,t)|² dx is the probability of finding the
particle between x and x + dx. Non-negativity follows directly.

---

## 3. Bug-to-test map

Each bug is detected by an identifiable test in `test_oscillator.py`. The middle
column reports results against `ai_generated_oscillator_apifixed.py`, the variant in
which only the crash has been repaired — this is the run that demonstrates each
physics bug is caught on its own merits rather than masked by the `AttributeError`.

| Bug | Detected by | Failure mode when only the crash is fixed |
|---|---|---|
| 1 — zero-point energy | `test_zero_point_energy_and_level_spacing` | E_0 = 0.0, expected 0.5 |
| 2 — dropped ground state | `test_plot_has_one_labelled_curve_per_state` | figure shows 4 curves, expected 5 |
| 3 — hallucinated API | every test in the suite | `AttributeError` at import-time call |
| 4 — normalization | `test_ground_state_matches_analytic_gaussian`, `test_states_are_unit_normalized[0–4]` | ∫\|ψ_0\|² = 1.772, and worse for higher n |
| 5 — amplitude vs density | `test_plotted_quantity_is_nonnegative` | plotted curve reaches negative values |

Aggregate results across the three script versions:

| Script | Result |
|---|---|
| `ai_generated_oscillator.py` (as delivered) | 19 failed |
| `ai_generated_oscillator_apifixed.py` (crash only) | 9 failed, 10 passed |
| `oscillator_fixed.py` (all five repaired) | 19 passed |

---

## 4. Note on citations

Equation numbers follow Griffiths & Schroeter, 3rd ed. The 2nd edition numbering
differs slightly in Chapter 2; if a different edition is used for grading, the
corresponding results are the harmonic-oscillator energy spectrum (Sec. 2.3), the
normalized stationary states in terms of Hermite polynomials (Sec. 2.3.2), and the
statistical interpretation of |Ψ|² (Sec. 1.2).
