from __future__ import annotations

import math
import unittest

from apex_runtime.physics.orbital import NBodySystem, OrbitalBody
from apex_runtime.physics.rigid_body import Quaternion, RigidBody6DOF
from apex_runtime.physics.wave import WaveSolver1D


class TestRealPhysics(unittest.TestCase):
    def test_orbital_symplectic_energy_conservation(self) -> None:
        sun = OrbitalBody(
            name="Sun",
            mass=1.989e30,
            position=[0.0, 0.0, 0.0],
            velocity=[0.0, 0.0, 0.0],
        )
        earth = OrbitalBody(
            name="Earth",
            mass=5.972e24,
            position=[1.496e11, 0.0, 0.0],
            velocity=[0.0, 29780.0, 0.0],
        )
        system = NBodySystem(bodies=[sun, earth])

        initial_inv = system.calculate_invariants()
        dt = 3600.0 * 24.0

        for _ in range(30):
            system.step(dt=dt, high_order=True)

        final_inv = system.calculate_invariants()

        energy_drift = abs(final_inv.total_energy - initial_inv.total_energy) / abs(
            initial_inv.total_energy
        )
        self.assertLess(energy_drift, 1e-6)

        initial_lz = initial_inv.angular_momentum[2]
        final_lz = final_inv.angular_momentum[2]
        ang_drift = abs(final_lz - initial_lz) / abs(initial_lz)
        self.assertLess(ang_drift, 1e-10)

    def test_rigid_body_quaternion_and_energy(self) -> None:
        q1 = Quaternion(1.0, 0.0, 0.0, 0.0)
        v = [1.0, 0.0, 0.0]
        self.assertEqual(q1.rotate_vector(v), [1.0, 0.0, 0.0])

        angle = math.pi / 2.0
        q_rot_z = Quaternion(math.cos(angle / 2.0), 0.0, 0.0, math.sin(angle / 2.0))
        rotated = q_rot_z.rotate_vector(v)
        self.assertAlmostEqual(rotated[0], 0.0, places=5)
        self.assertAlmostEqual(rotated[1], 1.0, places=5)
        self.assertAlmostEqual(rotated[2], 0.0, places=5)

        body = RigidBody6DOF(
            mass=10.0,
            inertia_tensor_diagonal=[2.0, 2.0, 4.0],
            velocity=[1.0, 0.0, 0.0],
            angular_velocity=[0.0, 0.0, 2.0],
        )
        initial_ke = body.kinetic_energy()
        self.assertAlmostEqual(initial_ke, 0.5 * 10.0 * 1.0 + 0.5 * 4.0 * (2.0**2))

        body.step(force=[0.0, 0.0, 0.0], torque=[0.0, 0.0, 0.0], dt=0.01)
        final_ke = body.kinetic_energy()
        self.assertAlmostEqual(initial_ke, final_ke, places=5)

    def test_wave_equation_fdtd_and_cfl_guard(self) -> None:
        with self.assertRaises(ValueError):
            WaveSolver1D(length=1.0, num_points=101, wave_speed=10.0, dt=0.01)

        solver = WaveSolver1D(length=10.0, num_points=101, wave_speed=1.0, dt=0.05)
        self.assertLessEqual(solver.cfl, 1.0)
        solver.initialize_gaussian(center=5.0, width=0.8, amplitude=1.0)

        res = solver.simulate(steps=100)
        self.assertEqual(len(res.final_amplitudes), 101)
        self.assertGreater(len(res.energy_history), 50)


if __name__ == "__main__":
    unittest.main()
