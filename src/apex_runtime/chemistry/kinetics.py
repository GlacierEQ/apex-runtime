from __future__ import annotations

import math
from dataclasses import dataclass

from apex_runtime.physics.constants import MOLAR_GAS_CONSTANT


@dataclass(frozen=True)
class ArrheniusKinetics:
    pre_exponential_factor: float
    activation_energy_joules: float

    def rate_constant(self, temperature_kelvin: float) -> float:
        return self.pre_exponential_factor * math.exp(
            -self.activation_energy_joules / (MOLAR_GAS_CONSTANT * temperature_kelvin)
        )


@dataclass(frozen=True)
class KineticsTrajectory:
    time_points: list[float]
    concentrations: dict[str, list[float]]
    equilibrium_reached: bool


class ReversibleReactionKinetics:
    def __init__(
        self,
        reactants: list[tuple[int, str]],
        products: list[tuple[int, str]],
        forward_kinetics: ArrheniusKinetics,
        reverse_kinetics: ArrheniusKinetics,
    ) -> None:
        self.reactants = reactants
        self.products = products
        self.forward_kinetics = forward_kinetics
        self.reverse_kinetics = reverse_kinetics

    def simulate(
        self,
        initial_concentrations: dict[str, float],
        temperature_kelvin: float,
        duration: float,
        dt: float,
    ) -> KineticsTrajectory:
        kf = self.forward_kinetics.rate_constant(temperature_kelvin)
        kr = self.reverse_kinetics.rate_constant(temperature_kelvin)

        species_list = list(initial_concentrations.keys())
        current_conc = {s: float(c) for s, c in initial_concentrations.items()}

        history: dict[str, list[float]] = {s: [current_conc[s]] for s in species_list}
        time_points: list[float] = [0.0]

        steps = int(duration / dt)
        eq_reached = False

        for step in range(steps):

            def compute_derivatives(conc: dict[str, float]) -> dict[str, float]:
                r_f = kf
                for nu, s in self.reactants:
                    r_f *= max(0.0, conc[s]) ** nu

                r_r = kr
                for nu, s in self.products:
                    r_r *= max(0.0, conc[s]) ** nu

                net_rate = r_f - r_r
                derivatives: dict[str, float] = dict.fromkeys(species_list, 0.0)

                for nu, s in self.reactants:
                    derivatives[s] -= nu * net_rate
                for nu, s in self.products:
                    derivatives[s] += nu * net_rate

                return derivatives

            k1 = compute_derivatives(current_conc)

            conc_k2 = {s: current_conc[s] + 0.5 * dt * k1[s] for s in species_list}
            k2 = compute_derivatives(conc_k2)

            conc_k3 = {s: current_conc[s] + 0.5 * dt * k2[s] for s in species_list}
            k3 = compute_derivatives(conc_k3)

            conc_k4 = {s: current_conc[s] + dt * k3[s] for s in species_list}
            k4 = compute_derivatives(conc_k4)

            max_delta = 0.0
            for s in species_list:
                delta = (dt / 6.0) * (k1[s] + 2.0 * k2[s] + 2.0 * k3[s] + k4[s])
                current_conc[s] = max(0.0, current_conc[s] + delta)
                max_delta = max(max_delta, abs(delta))
                history[s].append(current_conc[s])

            time_points.append((step + 1) * dt)
            if max_delta < 1e-11:
                eq_reached = True

        return KineticsTrajectory(
            time_points=time_points,
            concentrations=history,
            equilibrium_reached=eq_reached,
        )
