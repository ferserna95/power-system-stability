"""Test systems.

The WSCC 3-machine, 9-bus system is the standard benchmark for transient
stability studies. Data from P. M. Anderson and A. A. Fouad,
*Power System Control and Stability*, 2nd ed., IEEE Press, 2003, ch. 2.
All per-unit values are on a 100 MVA base.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Bus:
    id: int
    kind: str  # "slack", "pv" or "pq"
    v_set: float = 1.0  # voltage magnitude set point (slack and PV buses)
    p_gen: float = 0.0  # scheduled generation, pu (PV buses)
    p_load: float = 0.0  # pu
    q_load: float = 0.0  # pu


@dataclass(frozen=True)
class Branch:
    f: int
    t: int
    r: float
    x: float
    b: float = 0.0  # total line charging susceptance, pu

    @property
    def name(self) -> str:
        return f"{self.f}-{self.t}"


@dataclass(frozen=True)
class Generator:
    bus: int
    xd_prime: float  # transient reactance, pu
    H: float  # inertia constant, s (on system base)
    D: float = 0.0  # damping, pu power / pu speed


@dataclass(frozen=True)
class Case:
    name: str
    f_hz: float
    buses: tuple[Bus, ...]
    branches: tuple[Branch, ...]
    generators: tuple[Generator, ...]

    @property
    def n_bus(self) -> int:
        return len(self.buses)

    def branch_index(self, f: int, t: int) -> int:
        for k, br in enumerate(self.branches):
            if {br.f, br.t} == {f, t}:
                return k
        raise KeyError(f"No branch between buses {f} and {t}")

    def lines(self) -> list[Branch]:
        """Transmission lines (branches with charging), excluding transformers."""
        return [br for br in self.branches if br.b > 0]


def wscc9() -> Case:
    buses = (
        Bus(1, "slack", v_set=1.040),
        Bus(2, "pv", v_set=1.025, p_gen=1.63),
        Bus(3, "pv", v_set=1.025, p_gen=0.85),
        Bus(4, "pq"),
        Bus(5, "pq", p_load=1.25, q_load=0.50),
        Bus(6, "pq", p_load=0.90, q_load=0.30),
        Bus(7, "pq"),
        Bus(8, "pq", p_load=1.00, q_load=0.35),
        Bus(9, "pq"),
    )
    branches = (
        # generator step-up transformers
        Branch(1, 4, 0.0, 0.0576),
        Branch(2, 7, 0.0, 0.0625),
        Branch(3, 9, 0.0, 0.0586),
        # transmission lines
        Branch(4, 5, 0.0100, 0.0850, 0.176),
        Branch(4, 6, 0.0170, 0.0920, 0.158),
        Branch(5, 7, 0.0320, 0.1610, 0.306),
        Branch(6, 9, 0.0390, 0.1700, 0.358),
        Branch(7, 8, 0.0085, 0.0720, 0.149),
        Branch(8, 9, 0.0119, 0.1008, 0.209),
    )
    generators = (
        Generator(1, xd_prime=0.0608, H=23.64),
        Generator(2, xd_prime=0.1198, H=6.40),
        Generator(3, xd_prime=0.1813, H=3.01),
    )
    return Case("WSCC 9-bus", 60.0, buses, branches, generators)
