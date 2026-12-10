"""Validation against the published WSCC 9-bus results (Anderson & Fouad, ch. 2)."""

import numpy as np
import pytest

from gridstab import (
    Contingency,
    build_model,
    critical_clearing_time,
    reduced_admittance,
    simulate,
    with_inertia,
    wscc9,
)

BASE_CASE = Contingency(fault_bus=7, trip=(5, 7))


@pytest.fixture(scope="module")
def model():
    return build_model(wscc9())


# --- power flow -------------------------------------------------------------

def test_power_flow_voltages(model):
    published_vm = [1.040, 1.025, 1.025, 1.026, 0.996, 1.013, 1.026, 1.016, 1.032]
    published_va = [0.0, 9.3, 4.7, -2.2, -4.0, -3.7, 3.7, 0.7, 2.0]
    assert model.pf.converged
    np.testing.assert_allclose(model.pf.vm, published_vm, atol=1e-3)
    np.testing.assert_allclose(model.pf.va_deg, published_va, atol=0.1)


def test_power_flow_generation(model):
    S = model.pf.S_gen[:3]
    np.testing.assert_allclose(S.real, [0.716, 1.630, 0.850], atol=1e-3)
    np.testing.assert_allclose(S.imag, [0.270, 0.067, -0.109], atol=1e-3)


# --- classical model initialisation -------------------------------------------

def test_internal_emfs(model):
    np.testing.assert_allclose(model.E, [1.0566, 1.0502, 1.0170], atol=1e-3)
    # published angles use voltages rounded to 0.1 deg, hence the 0.05 deg tolerance
    np.testing.assert_allclose(np.degrees(model.delta0), [2.2717, 19.7315, 13.1752], atol=0.05)


def test_initial_point_is_equilibrium(model):
    pe = model.electrical_power(model.delta0, reduced_admittance(model))
    np.testing.assert_allclose(pe, model.Pm, atol=1e-9)


# --- Kron-reduced admittance matrices ---------------------------------------

def test_prefault_reduced_matrix(model):
    published = np.array([
        [0.846 - 2.988j, 0.287 + 1.513j, 0.210 + 1.226j],
        [0.287 + 1.513j, 0.420 - 2.724j, 0.213 + 1.088j],
        [0.210 + 1.226j, 0.213 + 1.088j, 0.277 - 2.368j],
    ])
    np.testing.assert_allclose(reduced_admittance(model), published, atol=2e-3)


def test_fault_on_reduced_matrix(model):
    published = np.array([
        [0.657 - 3.816j, 0.0, 0.070 + 0.631j],
        [0.0, 0.000 - 5.486j, 0.0],
        [0.070 + 0.631j, 0.0, 0.174 - 2.796j],
    ])
    np.testing.assert_allclose(reduced_admittance(model, fault_bus=7), published, atol=2e-3)


def test_post_fault_matrix_is_symmetric_and_differs(model):
    post = reduced_admittance(model, trip=(5, 7))
    np.testing.assert_allclose(post, post.T, atol=1e-12)
    assert not np.allclose(post, reduced_admittance(model))


# --- dynamics ------------------------------------------------------------------

def test_textbook_clearing_is_stable(model):
    # Anderson & Fouad clear the bus-7 fault after 5 cycles (83 ms): stable
    assert simulate(model, BASE_CASE, t_clear=0.083).stable


def test_critical_clearing_time_brackets_stability(model):
    cct = critical_clearing_time(model, BASE_CASE)
    assert 0.10 < cct < 0.30
    assert simulate(model, BASE_CASE, t_clear=cct - 0.005).stable
    assert not simulate(model, BASE_CASE, t_clear=cct + 0.005).stable


def test_less_inertia_means_less_time_to_clear(model):
    ccts = [critical_clearing_time(with_inertia(model, s), BASE_CASE) for s in (1.0, 0.7, 0.4)]
    assert ccts[0] > ccts[1] > ccts[2]


@pytest.mark.parametrize("scale", [0.4, 0.7])
def test_cct_scales_with_sqrt_of_inertia(model, scale):
    # Without damping, multiplying every H by k rescales time by sqrt(k) exactly,
    # so the critical clearing time must follow CCT(k) = sqrt(k) * CCT(1).
    base = critical_clearing_time(model, BASE_CASE, tol=1e-4)
    scaled = critical_clearing_time(with_inertia(model, scale), BASE_CASE, tol=1e-4)
    assert scaled == pytest.approx(np.sqrt(scale) * base, abs=1e-3)
