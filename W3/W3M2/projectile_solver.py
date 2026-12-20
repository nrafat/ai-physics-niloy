# AI-Generated Code — paste below this line. code generated with the help of AI (DUH)
import numpy as np
from scipy.integrate import solve_ivp


def simulate_projectile(v0: float, theta_deg: float, g: float = 9.81, b: float = 0.0):
    """Projectile with linear drag, integrated numerically.

    b is the drag coefficient per unit mass (s^-1):
        dvx/dt = -b*vx
        dvy/dt = -g - b*vy

    Returns (range_m, max_height_m, time_of_flight_s).
    """
    theta = np.radians(theta_deg)
    s0 = [0.0, 0.0, v0 * np.cos(theta), v0 * np.sin(theta)]

    def rhs(t, s):
        _, _, vx, vy = s
        return [vx, vy, -b * vx, -g - b * vy]

    def hit_ground(t, s):
        return s[1]
    hit_ground.terminal = True
    hit_ground.direction = -1

    def apex(t, s):
        return s[3]
    apex.terminal = False
    apex.direction = -1

    # Generous upper bound: vacuum flight time plus a slow terminal-velocity descent.
    t_max = 2.0 * v0 / g + (v0**2) * b / (2.0 * g**2) + 10.0

    sol = solve_ivp(
        rhs, (0.0, t_max), s0,
        events=(hit_ground, apex),
        rtol=1e-10, atol=1e-12,
        dense_output=True,
    )

    if sol.t_events[0].size == 0:
        raise RuntimeError("projectile never returned to the ground")

    t_land = float(sol.t_events[0][0])
    range_m = float(sol.y_events[0][0][0])

    if sol.t_events[1].size > 0:
        max_height_m = float(sol.y_events[1][0][1])
    else:
        ts = np.linspace(0.0, t_land, 20001)
        max_height_m = float(np.max(sol.sol(ts)[1]))

    return range_m, max_height_m, float(t_land)
