from __future__ import annotations

import pytest

from apex_runtime.chemistry.equilibrium import (
    STANDARD_PRESSURE_PA,
    minimize_gibbs_equilibrium,
)
from apex_runtime.chemistry.nasa7 import reaction_thermo_nasa7


def test_water_gas_shift_equilibrium_matches_exact_kp() -> None:
    temp_k = 1000.0
    result = minimize_gibbs_equilibrium(
        ["CO", "H2O", "CO2", "H2"],
        {"CO": 1.0, "H2O": 1.0},
        temperature_k=temp_k,
        pressure_pa=STANDARD_PRESSURE_PA,
    )
    assert result.element_residual < 1e-11
    assert result.kkt_residual < 1e-10
    assert result.total_moles == pytest.approx(2.0, rel=1e-11)

    moles = result.species_moles
    kp_observed = (moles["CO2"] * moles["H2"]) / (moles["CO"] * moles["H2O"])
    kp_exact = reaction_thermo_nasa7(
        {"CO": 1.0, "H2O": 1.0}, {"CO2": 1.0, "H2": 1.0}, temp_k
    ).equilibrium_constant_kp
    assert kp_observed == pytest.approx(kp_exact, rel=1e-9)


def test_coupled_methane_steam_reforming_and_wgs_le_chatelier() -> None:
    temp_k = 1100.0
    species = ["CH4", "H2O", "CO", "CO2", "H2"]
    eq_low_p = minimize_gibbs_equilibrium(
        species, {"CH4": 1.0, "H2O": 2.0}, temp_k, STANDARD_PRESSURE_PA
    )
    eq_high_p = minimize_gibbs_equilibrium(
        species, {"CH4": 1.0, "H2O": 2.0}, temp_k, 10.0 * STANDARD_PRESSURE_PA
    )

    assert eq_low_p.element_residual < 1e-11
    assert eq_high_p.element_residual < 1e-11

    y = eq_low_p.mole_fractions
    kp_smr_obs = (y["CO"] * (y["H2"] ** 3)) / (y["CH4"] * y["H2O"])
    kp_smr_exact = reaction_thermo_nasa7(
        {"CH4": 1.0, "H2O": 1.0}, {"CO": 1.0, "H2": 3.0}, temp_k
    ).equilibrium_constant_kp
    assert kp_smr_obs == pytest.approx(kp_smr_exact, rel=1e-8)

    kp_wgs_obs = (y["CO2"] * y["H2"]) / (y["CO"] * y["H2O"])
    kp_wgs_exact = reaction_thermo_nasa7(
        {"CO": 1.0, "H2O": 1.0}, {"CO2": 1.0, "H2": 1.0}, temp_k
    ).equilibrium_constant_kp
    assert kp_wgs_obs == pytest.approx(kp_wgs_exact, rel=1e-8)

    assert eq_high_p.species_moles["CH4"] > eq_low_p.species_moles["CH4"]


def test_ammonia_synthesis_haber_bosch_pressure_shift() -> None:
    temp_k = 700.0
    eq_1bar = minimize_gibbs_equilibrium(
        ["N2", "H2", "NH3"], {"N2": 1.0, "H2": 3.0}, temp_k, STANDARD_PRESSURE_PA
    )
    eq_100bar = minimize_gibbs_equilibrium(
        ["N2", "H2", "NH3"],
        {"N2": 1.0, "H2": 3.0},
        temp_k,
        100.0 * STANDARD_PRESSURE_PA,
    )
    assert eq_100bar.species_moles["NH3"] > eq_1bar.species_moles["NH3"]

    y = eq_100bar.mole_fractions
    p_ratio = 100.0
    kp_obs = (y["NH3"] ** 2) / (y["N2"] * (y["H2"] ** 3)) * (p_ratio**-2)
    kp_exact = reaction_thermo_nasa7(
        {"N2": 1.0, "H2": 3.0}, {"NH3": 2.0}, temp_k
    ).equilibrium_constant_kp
    assert kp_obs == pytest.approx(kp_exact, rel=1e-8)


def test_equilibrium_input_validation() -> None:
    with pytest.raises(ValueError, match="At least one"):
        minimize_gibbs_equilibrium([], {}, 1000.0)
    with pytest.raises(ValueError, match="Duplicate"):
        minimize_gibbs_equilibrium(["H2", "H2"], {"H2": 1.0}, 1000.0)
    with pytest.raises(ValueError, match="Temperature"):
        minimize_gibbs_equilibrium(["H2"], {"H2": 1.0}, -10.0)
    with pytest.raises(ValueError, match="Pressure"):
        minimize_gibbs_equilibrium(["H2"], {"H2": 1.0}, 1000.0, 0.0)
    with pytest.raises(ValueError, match="not in species_names"):
        minimize_gibbs_equilibrium(["H2"], {"O2": 1.0}, 1000.0)
    with pytest.raises(ValueError, match="non-negative"):
        minimize_gibbs_equilibrium(["H2"], {"H2": -1.0}, 1000.0)
    with pytest.raises(ValueError, match="elemental abundance"):
        minimize_gibbs_equilibrium(["H2"], {"H2": 0.0}, 1000.0)
