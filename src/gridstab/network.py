"""Network admittance matrix and Newton-Raphson power flow."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import root

from .cases import Case


def build_ybus(case: Case, skip: tuple[int, ...] = ()) -> np.ndarray:
    """Bus admittance matrix. ``skip`` holds branch indices left out (e.g. a tripped line)."""
    n = case.n_bus
    Y = np.zeros((n, n), dtype=complex)
    for k, br in enumerate(case.branches):
        if k in skip:
            continue
        i, j = br.f - 1, br.t - 1
        y = 1.0 / complex(br.r, br.x)
        half_b = 1j * br.b / 2.0
        Y[i, i] += y + half_b
        Y[j, j] += y + half_b
        Y[i, j] -= y
        Y[j, i] -= y
    return Y


@dataclass
class PowerFlowResult:
    V: np.ndarray  # complex bus voltages, pu
    S_gen: np.ndarray  # complex generation per bus, pu
    converged: bool

    @property
    def vm(self) -> np.ndarray:
        return np.abs(self.V)

    @property
    def va_deg(self) -> np.ndarray:
        return np.degrees(np.angle(self.V))


def power_flow(case: Case, tol: float = 1e-10) -> PowerFlowResult:
    """Solve the AC power flow (polar form) with a Newton-type solver."""
    Y = build_ybus(case)
    n = case.n_bus
    kinds = [b.kind for b in case.buses]
    p_sched = np.array([b.p_gen - b.p_load for b in case.buses])
    q_sched = np.array([-b.q_load for b in case.buses])

    ang_idx = [i for i in range(n) if kinds[i] != "slack"]
    mag_idx = [i for i in range(n) if kinds[i] == "pq"]

    vm0 = np.array([b.v_set if b.kind != "pq" else 1.0 for b in case.buses])

    def unpack(x: np.ndarray) -> np.ndarray:
        va = np.zeros(n)
        vm = vm0.copy()
        va[ang_idx] = x[: len(ang_idx)]
        vm[mag_idx] = x[len(ang_idx):]
        return vm * np.exp(1j * va)

    def mismatch(x: np.ndarray) -> np.ndarray:
        V = unpack(x)
        S = V * np.conj(Y @ V)
        dp = S.real[ang_idx] - p_sched[ang_idx]
        dq = S.imag[mag_idx] - q_sched[mag_idx]
        return np.concatenate([dp, dq])

    x0 = np.concatenate([np.zeros(len(ang_idx)), np.ones(len(mag_idx))])
    sol = root(mismatch, x0, method="hybr", tol=tol)
    V = unpack(sol.x)
    S_inj = V * np.conj(Y @ V)
    S_load = np.array([complex(b.p_load, b.q_load) for b in case.buses])
    converged = bool(sol.success and np.max(np.abs(mismatch(sol.x))) < 1e-8)
    return PowerFlowResult(V=V, S_gen=S_inj + S_load, converged=converged)
