from __future__ import annotations

import math
from dataclasses import dataclass

from apex_runtime.algorithms.roots import brentq

GAS_CONSTANT_J_MOL_K = 8.31446261815324


@dataclass(frozen=True)
class ThermoState:
    species: str
    temperature_k: float
    cp_j_mol_k: float
    enthalpy_j_mol: float
    entropy_j_mol_k: float
    gibbs_j_mol: float


@dataclass(frozen=True)
class ReactionThermo:
    temperature_k: float
    delta_h_j_mol: float
    delta_s_j_mol_k: float
    delta_g_j_mol: float
    equilibrium_constant_kp: float


@dataclass(frozen=True)
class Nasa7Thermo:
    """Two-range NASA-7 polynomial thermodynamic model (adapted from Cantera, BSD-3-Clause)."""

    name: str
    t_low: float
    t_mid: float
    t_high: float
    low_coeffs: tuple[float, float, float, float, float, float, float]
    high_coeffs: tuple[float, float, float, float, float, float, float]

    def evaluate(self, temperature_k: float) -> ThermoState:
        if temperature_k < self.t_low or temperature_k > self.t_high:
            raise ValueError(
                f"Temperature {temperature_k} K outside valid NASA-7 range "
                f"[{self.t_low}, {self.t_high}] K for {self.name}"
            )
        coeffs = self.low_coeffs if temperature_k <= self.t_mid else self.high_coeffs
        t = temperature_k
        t2 = t * t
        t3 = t2 * t
        t4 = t3 * t

        ct0 = coeffs[0]
        ct1 = coeffs[1] * t
        ct2 = coeffs[2] * t2
        ct3 = coeffs[3] * t3
        ct4 = coeffs[4] * t4

        cp_r = ct0 + ct1 + ct2 + ct3 + ct4
        h_rt = (
            ct0 + 0.5 * ct1 + (1.0 / 3.0) * ct2 + 0.25 * ct3 + 0.2 * ct4 + coeffs[5] / t
        )
        s_r = (
            ct0 * math.log(t)
            + ct1
            + 0.5 * ct2
            + (1.0 / 3.0) * ct3
            + 0.25 * ct4
            + coeffs[6]
        )

        cp = cp_r * GAS_CONSTANT_J_MOL_K
        h = h_rt * GAS_CONSTANT_J_MOL_K * t
        s = s_r * GAS_CONSTANT_J_MOL_K
        g = h - t * s
        return ThermoState(
            species=self.name,
            temperature_k=t,
            cp_j_mol_k=cp,
            enthalpy_j_mol=h,
            entropy_j_mol_k=s,
            gibbs_j_mol=g,
        )


GRI30_SPECIES: dict[str, Nasa7Thermo] = {
    "H2": Nasa7Thermo(
        name="H2",
        t_low=200.0,
        t_mid=1000.0,
        t_high=3500.0,
        low_coeffs=(
            2.34433112,
            7.98052075e-03,
            -1.9478151e-05,
            2.01572094e-08,
            -7.37611761e-12,
            -917.935173,
            0.683010238,
        ),
        high_coeffs=(
            3.3372792,
            -4.94024731e-05,
            4.99456778e-07,
            -1.79566394e-10,
            2.00255376e-14,
            -950.158922,
            -3.20502331,
        ),
    ),
    "O2": Nasa7Thermo(
        name="O2",
        t_low=200.0,
        t_mid=1000.0,
        t_high=3500.0,
        low_coeffs=(
            3.78245636,
            -2.99673416e-03,
            9.84730201e-06,
            -9.68129509e-09,
            3.24372837e-12,
            -1063.94356,
            3.65767573,
        ),
        high_coeffs=(
            3.28253784,
            1.48308754e-03,
            -7.57966669e-07,
            2.09470555e-10,
            -2.16717794e-14,
            -1088.45772,
            5.45323129,
        ),
    ),
    "H2O": Nasa7Thermo(
        name="H2O",
        t_low=200.0,
        t_mid=1000.0,
        t_high=3500.0,
        low_coeffs=(
            4.19864056,
            -2.0364341e-03,
            6.52040211e-06,
            -5.48797062e-09,
            1.77197817e-12,
            -3.02937267e04,
            -0.849032208,
        ),
        high_coeffs=(
            3.03399249,
            2.17691804e-03,
            -1.64072518e-07,
            -9.7041987e-11,
            1.68200992e-14,
            -3.00042971e04,
            4.9667701,
        ),
    ),
    "CO": Nasa7Thermo(
        name="CO",
        t_low=200.0,
        t_mid=1000.0,
        t_high=3500.0,
        low_coeffs=(
            3.57953347,
            -6.1035368e-04,
            1.01681433e-06,
            9.07005884e-10,
            -9.04424499e-13,
            -1.4344086e04,
            3.50840928,
        ),
        high_coeffs=(
            2.71518561,
            2.06252743e-03,
            -9.98825771e-07,
            2.30053008e-10,
            -2.03647716e-14,
            -1.41518724e04,
            7.81868772,
        ),
    ),
    "CO2": Nasa7Thermo(
        name="CO2",
        t_low=200.0,
        t_mid=1000.0,
        t_high=3500.0,
        low_coeffs=(
            2.35677352,
            8.98459677e-03,
            -7.12356269e-06,
            2.45919022e-09,
            -1.43699548e-13,
            -4.83719697e04,
            9.90105222,
        ),
        high_coeffs=(
            3.85746029,
            4.41437026e-03,
            -2.21481404e-06,
            5.23490188e-10,
            -4.72084164e-14,
            -4.8759166e04,
            2.27163806,
        ),
    ),
    "CH4": Nasa7Thermo(
        name="CH4",
        t_low=200.0,
        t_mid=1000.0,
        t_high=3500.0,
        low_coeffs=(
            5.14987613,
            -0.0136709788,
            4.91800599e-05,
            -4.84743026e-08,
            1.66693956e-11,
            -1.02466476e04,
            -4.64130376,
        ),
        high_coeffs=(
            0.074851495,
            0.0133909467,
            -5.73285809e-06,
            1.22292535e-09,
            -1.0181523e-13,
            -9468.34459,
            18.437318,
        ),
    ),
    "N2": Nasa7Thermo(
        name="N2",
        t_low=298.0,
        t_mid=1000.0,
        t_high=5000.0,
        low_coeffs=(
            3.298677,
            1.4082404e-03,
            -3.963222e-06,
            5.641515e-09,
            -2.444854e-12,
            -1020.8999,
            3.950372,
        ),
        high_coeffs=(
            2.92664,
            1.4879768e-03,
            -5.68476e-07,
            1.0097038e-10,
            -6.753351e-15,
            -922.7977,
            5.980528,
        ),
    ),
    "NH3": Nasa7Thermo(
        name="NH3",
        t_low=200.0,
        t_mid=1000.0,
        t_high=6000.0,
        low_coeffs=(
            4.2860274,
            -4.660523e-03,
            2.1718513e-05,
            -2.2808887e-08,
            8.2638046e-12,
            -6741.7285,
            -0.62537277,
        ),
        high_coeffs=(
            2.6344521,
            5.666256e-03,
            -1.7278676e-06,
            2.3867161e-10,
            -1.2578786e-14,
            -6544.6958,
            6.5662928,
        ),
    ),
    "NO": Nasa7Thermo(
        name="NO",
        t_low=200.0,
        t_mid=1000.0,
        t_high=6000.0,
        low_coeffs=(
            4.2184763,
            -4.638976e-03,
            1.1041022e-05,
            -9.3361354e-09,
            2.803577e-12,
            9844.623,
            2.2808464,
        ),
        high_coeffs=(
            3.2606056,
            1.1911043e-03,
            -4.2917048e-07,
            6.9457669e-11,
            -4.0336099e-15,
            9920.9746,
            6.3693027,
        ),
    ),
    "OH": Nasa7Thermo(
        name="OH",
        t_low=200.0,
        t_mid=1000.0,
        t_high=3500.0,
        low_coeffs=(
            3.99201543,
            -2.40131752e-03,
            4.61793841e-06,
            -3.88113333e-09,
            1.3641147e-12,
            3615.08056,
            -0.103925458,
        ),
        high_coeffs=(
            3.09288767,
            5.48429716e-04,
            1.26505228e-07,
            -8.79461556e-11,
            1.17412376e-14,
            3858.657,
            4.4766961,
        ),
    ),
}


def _lookup_species(name: str) -> Nasa7Thermo:
    if name not in GRI30_SPECIES:
        raise KeyError(f"Species '{name}' not found in GRI-Mech 3.0 NASA-7 registry")
    return GRI30_SPECIES[name]


def mixture_enthalpy(species_moles: dict[str, float], temperature_k: float) -> float:
    return sum(
        moles * _lookup_species(name).evaluate(temperature_k).enthalpy_j_mol
        for name, moles in species_moles.items()
    )


def reaction_thermo_nasa7(
    reactants: dict[str, float],
    products: dict[str, float],
    temperature_k: float,
) -> ReactionThermo:
    h_r = 0.0
    s_r = 0.0
    for name, moles in reactants.items():
        st = _lookup_species(name).evaluate(temperature_k)
        h_r += moles * st.enthalpy_j_mol
        s_r += moles * st.entropy_j_mol_k

    h_p = 0.0
    s_p = 0.0
    for name, moles in products.items():
        st = _lookup_species(name).evaluate(temperature_k)
        h_p += moles * st.enthalpy_j_mol
        s_p += moles * st.entropy_j_mol_k

    delta_h = h_p - h_r
    delta_s = s_p - s_r
    delta_g = delta_h - temperature_k * delta_s
    exponent = max(
        -700.0, min(700.0, -delta_g / (GAS_CONSTANT_J_MOL_K * temperature_k))
    )
    return ReactionThermo(
        temperature_k=temperature_k,
        delta_h_j_mol=delta_h,
        delta_s_j_mol_k=delta_s,
        delta_g_j_mol=delta_g,
        equilibrium_constant_kp=math.exp(exponent),
    )


def adiabatic_flame_temperature(
    reactants: dict[str, float],
    products: dict[str, float],
    initial_temp_k: float = 298.15,
    t_max_k: float = 3500.0,
) -> float:
    """Solve H_products(T_ad) = H_reactants(T_init) via Brent's root finder."""
    if not reactants or not products:
        raise ValueError("Reactants and products must be non-empty")
    h_reactants = mixture_enthalpy(reactants, initial_temp_k)
    t_low = max(_lookup_species(name).t_low for name in products)
    t_high = min(t_max_k, *(_lookup_species(name).t_high for name in products))
    if t_low >= t_high:
        raise ValueError("Invalid NASA-7 temperature bracket for product mixture")
    result = brentq(
        lambda temp: mixture_enthalpy(products, temp) - h_reactants,
        t_low,
        t_high,
        xtol=1e-9,
        rtol=1e-12,
    )
    return result.root
