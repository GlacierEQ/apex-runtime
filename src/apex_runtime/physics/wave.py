from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class WaveSimulation1DResult:
    wave_speed: float
    dx: float
    dt: float
    cfl_number: float
    energy_history: list[float]
    final_amplitudes: list[float]


class WaveSolver1D:
    def __init__(
        self,
        length: float,
        num_points: int,
        wave_speed: float,
        dt: float,
    ) -> None:
        self.length = length
        self.num_points = num_points
        self.c = wave_speed
        self.dx = length / (num_points - 1)
        self.dt = dt
        self.cfl = self.c * self.dt / self.dx

        if self.cfl > 1.0 + 1e-9:
            raise ValueError(
                f"CFL stability condition violated: c*dt/dx = {self.cfl:.4f} > 1.0"
            )

        self.u_prev = [0.0] * num_points
        self.u_curr = [0.0] * num_points
        self.u_next = [0.0] * num_points
        self.time = 0.0

    def initialize_gaussian(
        self, center: float, width: float, amplitude: float = 1.0
    ) -> None:
        for i in range(self.num_points):
            x = i * self.dx
            val = amplitude * math.exp(-((x - center) ** 2) / (2.0 * width * width))
            self.u_curr[i] = val
            self.u_prev[i] = val

    def step(self) -> None:
        c_sq = (self.cfl) ** 2
        for i in range(1, self.num_points - 1):
            laplacian = self.u_curr[i + 1] - 2.0 * self.u_curr[i] + self.u_curr[i - 1]
            self.u_next[i] = 2.0 * self.u_curr[i] - self.u_prev[i] + c_sq * laplacian

        self.u_next[0] = 0.0
        self.u_next[-1] = 0.0

        self.u_prev = list(self.u_curr)
        self.u_curr = list(self.u_next)
        self.time += self.dt

    def compute_total_energy(self) -> float:
        total = 0.0
        for i in range(1, self.num_points - 1):
            v = (self.u_curr[i] - self.u_prev[i]) / self.dt
            spatial_grad = (self.u_curr[i + 1] - self.u_curr[i - 1]) / (2.0 * self.dx)
            kinetic = 0.5 * (v**2)
            potential = 0.5 * (self.c**2) * (spatial_grad**2)
            total += (kinetic + potential) * self.dx
        return total

    def simulate(self, steps: int) -> WaveSimulation1DResult:
        energy_history: list[float] = [self.compute_total_energy()]
        for _ in range(steps):
            self.step()
            energy_history.append(self.compute_total_energy())

        return WaveSimulation1DResult(
            wave_speed=self.c,
            dx=self.dx,
            dt=self.dt,
            cfl_number=self.cfl,
            energy_history=energy_history,
            final_amplitudes=list(self.u_curr),
        )
