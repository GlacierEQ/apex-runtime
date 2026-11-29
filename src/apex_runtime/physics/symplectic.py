from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

VectorType = list[float]
AccelerationFn = Callable[[list[VectorType]], list[VectorType]]


@dataclass
class SymplecticState:
    positions: list[VectorType]
    velocities: list[VectorType]
    masses: list[float]
    time: float = 0.0


class VelocityVerletIntegrator:
    def step(
        self,
        state: SymplecticState,
        dt: float,
        acceleration_fn: AccelerationFn,
    ) -> None:
        n_bodies = len(state.positions)
        dim = len(state.positions[0])

        acc_initial = acceleration_fn(state.positions)

        half_dt = 0.5 * dt
        for i in range(n_bodies):
            for d in range(dim):
                state.velocities[i][d] += acc_initial[i][d] * half_dt
                state.positions[i][d] += state.velocities[i][d] * dt

        acc_next = acceleration_fn(state.positions)

        for i in range(n_bodies):
            for d in range(dim):
                state.velocities[i][d] += acc_next[i][d] * half_dt

        state.time += dt


class ForestRuthIntegrator:
    def __init__(self) -> None:
        cbrt_2 = 2.0 ** (1.0 / 3.0)
        self.w1 = 1.0 / (2.0 - cbrt_2)
        self.w0 = -cbrt_2 / (2.0 - cbrt_2)

        self.c1 = self.w1 / 2.0
        self.c2 = (self.w0 + self.w1) / 2.0
        self.c3 = (self.w0 + self.w1) / 2.0
        self.c4 = self.w1 / 2.0

        self.d1 = self.w1
        self.d2 = self.w0
        self.d3 = self.w1

    def step(
        self,
        state: SymplecticState,
        dt: float,
        acceleration_fn: AccelerationFn,
    ) -> None:
        n_bodies = len(state.positions)
        dim = len(state.positions[0])

        substeps = [
            (self.c1 * dt, self.d1 * dt),
            (self.c2 * dt, self.d2 * dt),
            (self.c3 * dt, self.d3 * dt),
        ]

        for c_dt, d_dt in substeps:
            for i in range(n_bodies):
                for d in range(dim):
                    state.positions[i][d] += state.velocities[i][d] * c_dt
            acc = acceleration_fn(state.positions)
            for i in range(n_bodies):
                for d in range(dim):
                    state.velocities[i][d] += acc[i][d] * d_dt

        for i in range(n_bodies):
            for d in range(dim):
                state.positions[i][d] += state.velocities[i][d] * (self.c4 * dt)

        state.time += dt
