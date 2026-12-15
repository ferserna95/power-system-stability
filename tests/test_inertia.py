import pandas as pd
import pytest

from gridstab.inertia import (
    InertiaAssumptions,
    build_indicators,
    generation_mix,
    kinetic_energy,
    rocof,
    trend_sensitivity,
)

A = InertiaAssumptions(H={"hydro": 3.0, "thermal": 4.0, "cogeneration": 2.5}, power_factor=0.9)


def frame(**cols):
    return pd.DataFrame({k: [v] for k, v in cols.items()})


def test_kinetic_energy_by_hand():
    df = frame(p_hydro=900.0, cap_hydro=1800.0, p_thermal=450.0, cap_thermal=900.0, p_solar=500.0)
    ek = kinetic_energy(df, A).iloc[0]
    # low: (3*900 + 4*450) / 0.9 = 5000 MW·s ; high: (3*1800 + 4*900) / 0.9 = 10000 MW·s
    assert ek.ek_low == pytest.approx(5.0)
    assert ek.ek_high == pytest.approx(10.0)
    assert ek.ek_mid == pytest.approx(7.5)


def test_solar_adds_no_inertia():
    base = frame(p_hydro=1000.0, cap_hydro=1000.0)
    with_solar = frame(p_hydro=1000.0, cap_hydro=1000.0, p_solar=800.0, cap_solar=900.0)
    assert kinetic_energy(base, A).equals(kinetic_energy(with_solar, A))


def test_replacing_hydro_with_solar_lowers_inertia():
    before = frame(p_hydro=1000.0, cap_hydro=1200.0, p_solar=0.0)
    after = frame(p_hydro=600.0, cap_hydro=700.0, p_solar=400.0)
    assert kinetic_energy(after, A).ek_mid[0] < kinetic_energy(before, A).ek_mid[0]


def test_rocof_formula():
    # 300 MW lost, 60 Hz, 30 GW·s stored: 300 * 60 / (2 * 30000) = 0.3 Hz/s
    assert rocof(30.0, InertiaAssumptions(contingency_mw=300.0)) == pytest.approx(0.3)


def test_lower_bound_never_exceeds_upper_bound():
    df = pd.DataFrame({"p_hydro": [10.0, 500.0], "cap_hydro": [100.0, 500.0],
                       "p_thermal": [0.0, 200.0], "cap_thermal": [0.0, 300.0]})
    ek = kinetic_energy(df, A)
    assert (ek.ek_low <= ek.ek_high).all()


def test_mix_shares():
    mix = generation_mix(frame(p_hydro=600.0, p_thermal=200.0, p_solar=150.0, p_wind=50.0)).iloc[0]
    assert mix.total == pytest.approx(1000.0)
    assert mix.solar_share == pytest.approx(0.15)
    assert mix.inverter_share == pytest.approx(0.20)


def test_indicators_columns():
    df = frame(p_hydro=900.0, cap_hydro=1800.0, p_solar=100.0, demand=1000.0)
    out = build_indicators(df, A)
    assert {"ek_mid", "h_sys_mid", "rocof_mid", "rocof_worst", "solar_share"} <= set(out.columns)
    assert out.rocof_worst[0] > out.rocof_mid[0]


def two_years(thermal_last: float) -> pd.DataFrame:
    """Midday hours of two years: same hydro, thermal output changes between them."""
    idx = pd.to_datetime(["2024-03-01 12:00", "2026-03-01 12:00"])
    return pd.DataFrame({"p_hydro": [600.0, 600.0], "cap_hydro": [600.0, 600.0],
                         "p_thermal": [400.0, thermal_last], "cap_thermal": [400.0, thermal_last],
                         "p_solar": [0.0, 400.0 - thermal_last], "demand": [1000.0, 1000.0]},
                        index=idx)


def test_uniform_scaling_cannot_move_the_trend():
    df = two_years(thermal_last=100.0)
    out = trend_sensitivity(df, {"hydro": (2.1, 3.0, 3.9), "thermal": (2.8, 4.0, 5.2)},
                            hours=(12,), years=(2024, 2026))
    assert len(out) == 9
    same_factor = out[(out.H_hydro / 3.0).round(6) == (out.H_thermal / 4.0).round(6)]
    assert same_factor.change_pct.round(9).nunique() == 1


def test_per_technology_h_moves_the_trend_when_the_mix_shifts():
    df = two_years(thermal_last=100.0)  # thermal falls, hydro steady
    out = trend_sensitivity(df, {"thermal": (2.0, 6.0)}, hours=(12,), years=(2024, 2026))
    low, high = out.set_index("H_thermal").change_pct[[2.0, 6.0]]
    # losing thermal costs more inertia the more inertia each thermal MW carries
    assert high < low < 0
    # by hand: Ek = (3*600 + H*P_thermal)/0.9, demand constant
    assert low == pytest.approx(((1800 + 200) / (1800 + 800) - 1) * 100)
