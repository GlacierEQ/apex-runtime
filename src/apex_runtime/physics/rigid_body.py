from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Quaternion:
    w: float
    x: float
    y: float
    z: float

    def normalize(self) -> Quaternion:
        mag = math.hypot(self.w, self.x, self.y, self.z)
        if mag < 1e-12:
            return Quaternion(1.0, 0.0, 0.0, 0.0)
        return Quaternion(self.w / mag, self.x / mag, self.y / mag, self.z / mag)

    def multiply(self, other: Quaternion) -> Quaternion:
        return Quaternion(
            w=self.w * other.w - self.x * other.x - self.y * other.y - self.z * other.z,
            x=self.w * other.x + self.x * other.w + self.y * other.z - self.z * other.y,
            y=self.w * other.y - self.x * other.z + self.y * other.w + self.z * other.x,
            z=self.w * other.z + self.x * other.y - self.y * other.x + self.z * other.w,
        )

    def rotate_vector(self, v: list[float]) -> list[float]:
        q_v = Quaternion(0.0, v[0], v[1], v[2])
        q_inv = Quaternion(self.w, -self.x, -self.y, -self.z)
        rotated = self.multiply(q_v).multiply(q_inv)
        return [rotated.x, rotated.y, rotated.z]


class RigidBody6DOF:
    def __init__(
        self,
        mass: float,
        inertia_tensor_diagonal: list[float],
        position: list[float] | None = None,
        velocity: list[float] | None = None,
        attitude: Quaternion | None = None,
        angular_velocity: list[float] | None = None,
    ) -> None:
        self.mass = mass
        self.ixx, self.iyy, self.izz = inertia_tensor_diagonal
        self.position = list(position or [0.0, 0.0, 0.0])
        self.velocity = list(velocity or [0.0, 0.0, 0.0])
        self.attitude = attitude or Quaternion(1.0, 0.0, 0.0, 0.0)
        self.angular_velocity = list(angular_velocity or [0.0, 0.0, 0.0])

    def step(self, force: list[float], torque: list[float], dt: float) -> None:
        for i in range(3):
            acc = force[i] / self.mass
            self.velocity[i] += acc * dt
            self.position[i] += self.velocity[i] * dt

        wx, wy, wz = self.angular_velocity
        dwx_dt = (torque[0] - (self.izz - self.iyy) * wy * wz) / self.ixx
        dwy_dt = (torque[1] - (self.ixx - self.izz) * wz * wx) / self.iyy
        dwz_dt = (torque[2] - (self.iyy - self.ixx) * wx * wy) / self.izz

        self.angular_velocity[0] += dwx_dt * dt
        self.angular_velocity[1] += dwy_dt * dt
        self.angular_velocity[2] += dwz_dt * dt

        omega_q = Quaternion(
            0.0,
            self.angular_velocity[0],
            self.angular_velocity[1],
            self.angular_velocity[2],
        )
        q_dot = self.attitude.multiply(omega_q)
        half_dt = 0.5 * dt
        new_q = Quaternion(
            w=self.attitude.w + q_dot.w * half_dt,
            x=self.attitude.x + q_dot.x * half_dt,
            y=self.attitude.y + q_dot.y * half_dt,
            z=self.attitude.z + q_dot.z * half_dt,
        )
        self.attitude = new_q.normalize()

    def kinetic_energy(self) -> float:
        translational = 0.5 * self.mass * sum(v * v for v in self.velocity)
        wx, wy, wz = self.angular_velocity
        rotational = 0.5 * (
            self.ixx * wx * wx + self.iyy * wy * wy + self.izz * wz * wz
        )
        return translational + rotational
