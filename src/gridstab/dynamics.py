"""Classical-model multimachine transient stability.

Each generator is a constant voltage E' behind its transient reactance x'd,
loads are constant impedances, and the network is reduced to the generator
internal nodes (Kron reduction). The rotor dynamics follow the swing equation

    (2H / ws) d(dw)/dt = Pm - Pe - D dw,     d(delta)/dt = dw

with ``dw`` the rotor speed deviation in rad/s.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.integrate import solve_ivp

from .cases import Case
from .network import PowerFlowResult, build_ybus, power_flow


@dataclass(frozen=True)
class Contingency:
    """Bolted three-phase fault at ``fault_bus``, cleared by tripping ``trip``."""

    fault_bus: int
    trip: tuple[int, int]

    @property
    def label(self) -> str:
        return f"Fault at bus {self.fault_bus}, trip line {self.trip[0]}-{self.trip[1]}"


@dataclass
class ClassicalModel:
    case: Case
    pf: PowerFlowResult
    E: np.ndarray  # internal EMF magnitudes, pu
    delta0: np.ndarray  # initial rotor angles, rad
    Pm: np.ndarray  # mechanical power, pu
    M: np.ndarray  # 2H / ws
    D: np.ndarray

    @property
    def n_gen(self) -> int:
        return len(self.E)

    def electrical_power(self, delta: np.ndarray, Y: np.ndarray) -> np.ndarray:
        V = self.E * np.exp(1j * delta)
        return np.real(V * np.conj(Y @ V))


def build_model(case: Case) -> ClassicalModel:
    """Initialise the classical model from the power flow solution."""
    pf = power_flow(case)
    if not pf.converged:
        raise RuntimeError("Power flow did not converge")
    gen_bus = np.array([g.bus - 1 for g in case.generators])
    xd = np.array([g.xd_prime for g in case.generators])
    V = pf.V[gen_bus]
    S = pf.S_gen[gen_bus]
    I = np.conj(S / V)
    E_c = V + 1j * xd * I
    ws = 2 * np.pi * case.f_hz
    H = np.array([g.H for g in case.generators])
    return ClassicalModel(
        case=case,
        pf=pf,
        E=np.abs(E_c),
        delta0=np.angle(E_c),
        Pm=S.real.copy(),
        M=2 * H / ws,
        D=np.array([g.D for g in case.generators]),
    )


def reduced_admittance(
    model: ClassicalModel,
    fault_bus: int | None = None,
    trip: tuple[int, int] | None = None,
) -> np.ndarray:
    """Admittance matrix reduced to the generator internal nodes.

    A bolted fault at ``fault_bus`` grounds that bus (its node is removed before
    the reduction); ``trip`` removes a branch from the network.
    """
    case = model.case
    skip = () if trip is None else (case.branch_index(*trip),)
    Ybus = build_ybus(case, skip=skip)

    # constant-impedance loads from the pre-fault operating point
    vm = model.pf.vm
    for k, b in enumerate(case.buses):
        if b.p_load or b.q_load:
            Ybus[k, k] += complex(b.p_load, -b.q_load) / vm[k] ** 2

    n, ng = case.n_bus, model.n_gen
    Y = np.zeros((n + ng, n + ng), dtype=complex)
    Y[:n, :n] = Ybus
    for g, gen in enumerate(case.generators):
        y = 1.0 / (1j * gen.xd_prime)
        i, k = n + g, gen.bus - 1
        Y[i, i] += y
        Y[k, k] += y
        Y[i, k] -= y
        Y[k, i] -= y

    keep = list(range(n, n + ng))
    elim = [k for k in range(n) if k != (None if fault_bus is None else fault_bus - 1)]
    Yaa = Y[np.ix_(keep, keep)]
    Yab = Y[np.ix_(keep, elim)]
    Ybb = Y[np.ix_(elim, elim)]
    return Yaa - Yab @ np.linalg.solve(Ybb, Yab.T)


@dataclass
class Simulation:
    t: np.ndarray
    delta: np.ndarray  # rad, shape (n_gen, len(t))
    omega: np.ndarray  # speed deviation, rad/s
    t_clear: float

    @property
    def max_angle_spread_deg(self) -> float:
        spread = self.delta.max(axis=0) - self.delta.min(axis=0)
        return float(np.degrees(spread.max()))

    @property
    def stable(self) -> bool:
        return self.max_angle_spread_deg < 180.0

    def relative_angles_deg(self, ref: int = 0) -> np.ndarray:
        return np.degrees(self.delta - self.delta[ref])


def simulate(
    model: ClassicalModel,
    contingency: Contingency,
    t_clear: float,
    t_end: float = 3.0,
    dt: float = 0.002,
) -> Simulation:
    """Fault applied at t = 0 and cleared at ``t_clear`` by tripping the line."""
    Y_fault = reduced_admittance(model, fault_bus=contingency.fault_bus)
    Y_post = reduced_admittance(model, trip=contingency.trip)
    ng = model.n_gen

    def rhs(_t, x, Y):
        delta, w = x[:ng], x[ng:]
        pe = model.electrical_power(delta, Y)
        return np.concatenate([w, (model.Pm - pe - model.D * w) / model.M])

    def lost_synchronism(_t, x, _Y):
        d = x[:ng]
        return 2 * np.pi - (d.max() - d.min())

    lost_synchronism.terminal = True

    opts = dict(method="DOP853", rtol=1e-9, atol=1e-11, max_step=dt)
    x0 = np.concatenate([model.delta0, np.zeros(ng)])
    if t_clear > 0:
        t1 = np.append(np.arange(0.0, t_clear, dt), t_clear)
        s1 = solve_ivp(rhs, (0.0, t_clear), x0, t_eval=t1, args=(Y_fault,), **opts)
        x1, t_on, y_on = s1.y[:, -1], s1.t[:-1], s1.y[:, :-1]
    else:
        x1, t_on, y_on = x0, np.empty(0), np.empty((2 * ng, 0))

    t2 = np.clip(np.arange(t_clear, t_end + dt / 2, dt), t_clear, t_end)
    s2 = solve_ivp(
        rhs, (t_clear, t_end), x1, t_eval=t2, args=(Y_post,),
        events=lost_synchronism, **opts,
    )
    t = np.concatenate([t_on, s2.t])
    y = np.concatenate([y_on, s2.y], axis=1)
    return Simulation(t=t, delta=y[:ng], omega=y[ng:], t_clear=t_clear)


def critical_clearing_time(
    model: ClassicalModel,
    contingency: Contingency,
    t_max: float = 1.0,
    tol: float = 5e-4,
    t_end: float = 3.0,
) -> float:
    """Longest fault duration the system survives, found by bisection (s).

    Returns ``t_max`` if the system is still stable when cleared at ``t_max``.
    """
    lo, hi = 0.0, t_max
    if simulate(model, contingency, hi, t_end=t_end, dt=0.005).stable:
        return t_max
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if simulate(model, contingency, mid, t_end=t_end, dt=0.005).stable:
            lo = mid
        else:
            hi = mid
    return lo


def screen_contingencies(model: ClassicalModel, **kwargs) -> list[tuple[Contingency, float]]:
    """CCT for a fault at each end of every transmission line, most severe first."""
    results = []
    for br in model.case.lines():
        for bus in (br.f, br.t):
            c = Contingency(fault_bus=bus, trip=(br.f, br.t))
            results.append((c, critical_clearing_time(model, c, **kwargs)))
    return sorted(results, key=lambda r: r[1])


def with_inertia(model: ClassicalModel, scale: float) -> ClassicalModel:
    """Same operating point with every inertia constant H multiplied by ``scale``."""
    return replace(model, M=model.M * scale)
