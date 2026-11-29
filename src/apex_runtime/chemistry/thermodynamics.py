from __future__ import annotations

import math
from dataclasses import dataclass

from apex_runtime.physics.constants import MOLAR_GAS_CONSTANT


@dataclass(frozen=True)
class ThermodynamicProperties:
    formula: str
    delta_h_f: float
    standard_entropy: float
    delta_g_f: float


@dataclass(frozen=True)
class ReactionThermodynamics:
    temperature_kelvin: float
    delta_h_rxn: float
    delta_s_rxn: float
    delta_g_rxn: float
    equilibrium_constant: float
    is_spontaneous: bool
    is_exothermic: bool


THERMODYNAMIC_DATABASE: dict[str, ThermodynamicProperties] = {
    "H2": ThermodynamicProperties(
        "H2", delta_h_f=0.0, standard_entropy=130.68, delta_g_f=0.0
    ),
    "O2": ThermodynamicProperties(
        "O2", delta_h_f=0.0, standard_entropy=205.15, delta_g_f=0.0
    ),
    "N2": ThermodynamicProperties(
        "N2", delta_h_f=0.0, standard_entropy=191.61, delta_g_f=0.0
    ),
    "H2O": ThermodynamicProperties(
        "H2O", delta_h_f=-241.82e3, standard_entropy=188.83, delta_g_f=-228.57e3
    ),
    "CO2": ThermodynamicProperties(
        "CO2", delta_h_f=-393.51e3, standard_entropy=213.74, delta_g_f=-394.39e3
    ),
    "CO": ThermodynamicProperties(
        "CO", delta_h_f=-110.53e3, standard_entropy=197.67, delta_g_f=-137.17e3
    ),
    "CH4": ThermodynamicProperties(
        "CH4", delta_h_f=-74.87e3, standard_entropy=186.26, delta_g_f=-50.72e3
    ),
    "NH3": ThermodynamicProperties(
        "NH3", delta_h_f=-45.90e3, standard_entropy=192.77, delta_g_f=-16.45e3
    ),
    "NO": ThermodynamicProperties(
        "NO", delta_h_f=90.29e3, standard_entropy=210.76, delta_g_f=86.57e3
    ),
    "NO2": ThermodynamicProperties(
        "NO2", delta_h_f=33.18e3, standard_entropy=240.06, delta_g_f=51.31e3
    ),
    "SO2": ThermodynamicProperties(
        "SO2", delta_h_f=-296.84e3, standard_entropy=248.22, delta_g_f=-300.19e3
    ),
    "SO3": ThermodynamicProperties(
        "SO3", delta_h_f=-395.72e3, standard_entropy=256.76, delta_g_f=-371.06e3
    ),
}


def compute_reaction_thermodynamics(
    reactants: list[tuple[int, str]],
    products: list[tuple[int, str]],
    temperature_kelvin: float = 298.15,
) -> ReactionThermodynamics:
    delta_h_rxn = 0.0
    delta_s_rxn = 0.0

    for coeff, species in products:
        if species not in THERMODYNAMIC_DATABASE:
            raise KeyError(f"Species '{species}' not in thermodynamic database")
        data = THERMODYNAMIC_DATABASE[species]
        delta_h_rxn += coeff * data.delta_h_f
        delta_s_rxn += coeff * data.standard_entropy

    for coeff, species in reactants:
        if species not in THERMODYNAMIC_DATABASE:
            raise KeyError(f"Species '{species}' not in thermodynamic database")
        data = THERMODYNAMIC_DATABASE[species]
        delta_h_rxn -= coeff * data.delta_h_f
        delta_s_rxn -= coeff * data.standard_entropy

    delta_g_rxn = delta_h_rxn - temperature_kelvin * delta_s_rxn

    exponent = -delta_g_rxn / (MOLAR_GAS_CONSTANT * temperature_kelvin)
    exponent_clamped = max(-700.0, min(700.0, exponent))
    k_eq = math.exp(exponent_clamped)

    return ReactionThermodynamics(
        temperature_kelvin=temperature_kelvin,
        delta_h_rxn=delta_h_rxn,
        delta_s_rxn=delta_s_rxn,
        delta_g_rxn=delta_g_rxn,
        equilibrium_constant=k_eq,
        is_spontaneous=delta_g_rxn < 0.0,
        is_exothermic=delta_h_rxn < 0.0,
    )
