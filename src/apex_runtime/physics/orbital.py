from __future__ import annotations

import math
from dataclasses import dataclass

from .constants import GRAVITATIONAL_CONSTANT
from .symplectic import ForestRuthIntegrator, SymplecticState, VelocityVerletIntegrator


@dataclass(frozen=True)
class OrbitalBody:
    name: str
    mass: float
    position: list[float]
    velocity: list[float]


@dataclass(frozen=True)
class OrbitalInvariants:
    total_energy: float
    kinetic_energy: float
    potential_energy: float
    linear_momentum: list[float]
    angular_momentum: list[float]


class NBodySystem:
    def __init__(
        self,
        bodies: list[OrbitalBody],
        softening_length: float = 0.0,
        gravitational_constant: float = GRAVITATIONAL_CONSTANT,
    ) -> None:
        self.body_names = [b.name for b in bodies]
        self.masses = [b.mass for b in bodies]
        self.positions = [[float(x) for x in b.position] for b in bodies]
        self.velocities = [[float(v) for v in b.velocity] for b in bodies]
        self.softening_sq = softening_length * softening_length
        self.g = gravitational_constant

        self.state = SymplecticState(
            positions=self.positions,
            velocities=self.velocities,
            masses=self.masses,
            time=0.0,
        )
        self.verlet_integrator = VelocityVerletIntegrator()
        self.forest_ruth_integrator = ForestRuthIntegrator()

    def compute_accelerations(self, positions: list[list[float]]) -> list[list[float]]:
        n = len(positions)
        dim = len(positions[0])
        acc = [[0.0] * dim for _ in range(n)]

        for i in range(n):
            for j in range(i + 1, n):
                diff = [positions[j][d] - positions[i][d] for d in range(dim)]
                dist_sq = sum(d * d for d in diff) + self.softening_sq
                dist = math.sqrt(dist_sq)
                dist_cube = dist_sq * dist

                factor_i = self.g * self.masses[j] / dist_cube
                factor_j = self.g * self.masses[i] / dist_cube

                for d in range(dim):
                    acc[i][d] += diff[d] * factor_i
                    acc[j][d] -= diff[d] * factor_j

        return acc

    def step(self, dt: float, high_order: bool = True) -> None:
        if high_order:
            self.forest_ruth_integrator.step(self.state, dt, self.compute_accelerations)
        else:
            self.verlet_integrator.step(self.state, dt, self.compute_accelerations)

    def calculate_invariants(self) -> OrbitalInvariants:
        n = len(self.state.positions)
        dim = len(self.state.positions[0])

        kinetic_energy = 0.0
        linear_momentum = [0.0] * dim
        for i in range(n):
            m = self.state.masses[i]
            v_sq = sum(v * v for v in self.state.velocities[i])
            kinetic_energy += 0.5 * m * v_sq
            for d in range(dim):
                linear_momentum[d] += m * self.state.velocities[i][d]

        potential_energy = 0.0
        for i in range(n):
            for j in range(i + 1, n):
                diff = [
                    self.state.positions[j][d] - self.state.positions[i][d]
                    for d in range(dim)
                ]
                dist = math.sqrt(sum(d * d for d in diff) + self.softening_sq)
                potential_energy -= (
                    self.g * self.state.masses[i] * self.state.masses[j] / dist
                )

        angular_momentum = [0.0, 0.0, 0.0]
        if dim == 3:
            for i in range(n):
                m = self.state.masses[i]
                rx, ry, rz = self.state.positions[i]
                vx, vy, vz = self.state.velocities[i]
                angular_momentum[0] += m * (ry * vz - rz * vy)
                angular_momentum[1] += m * (rz * vx - rx * vz)
                angular_momentum[2] += m * (rx * vy - ry * vx)
        elif dim == 2:
            for i in range(n):
                m = self.state.masses[i]
                rx, ry = self.state.positions[i]
                vx, vy = self.state.velocities[i]
                angular_momentum[2] += m * (rx * vy - ry * vx)

        return OrbitalInvariants(
            total_energy=kinetic_energy + potential_energy,
            kinetic_energy=kinetic_energy,
            potential_energy=potential_energy,
            linear_momentum=linear_momentum,
            angular_momentum=angular_momentum,
        )
