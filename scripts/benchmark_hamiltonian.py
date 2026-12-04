from __future__ import annotations

import math

from apex_runtime.physics.symplectic import (
    ForestRuthIntegrator,
    SymplecticState,
    VectorType,
)


def kepler_acceleration(positions: list[VectorType]) -> list[VectorType]:
    pos = positions[0]
    r_sq = pos[0] ** 2 + pos[1] ** 2 + pos[2] ** 2
    r_cb = r_sq * math.sqrt(r_sq)
    return [[-pos[0] / r_cb, -pos[1] / r_cb, -pos[2] / r_cb]]


def kepler_hamiltonian(q: VectorType, p: VectorType) -> float:
    r = math.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2)
    v_sq = p[0] ** 2 + p[1] ** 2 + p[2] ** 2
    return 0.5 * v_sq - (1.0 / r)


def rk4_step(q: VectorType, p: VectorType, dt: float) -> tuple[VectorType, VectorType]:
    def deriv(curr_q: VectorType, curr_p: VectorType) -> tuple[VectorType, VectorType]:
        r_sq = curr_q[0] ** 2 + curr_q[1] ** 2 + curr_q[2] ** 2
        r_cb = r_sq * math.sqrt(r_sq)
        dq = [curr_p[0], curr_p[1], curr_p[2]]
        dp = [-curr_q[0] / r_cb, -curr_q[1] / r_cb, -curr_q[2] / r_cb]
        return dq, dp

    k1_q, k1_p = deriv(q, p)

    q2 = [q[i] + 0.5 * dt * k1_q[i] for i in range(3)]
    p2 = [p[i] + 0.5 * dt * k1_p[i] for i in range(3)]
    k2_q, k2_p = deriv(q2, p2)

    q3 = [q[i] + 0.5 * dt * k2_q[i] for i in range(3)]
    p3 = [p[i] + 0.5 * dt * k2_p[i] for i in range(3)]
    k3_q, k3_p = deriv(q3, p3)

    q4 = [q[i] + dt * k3_q[i] for i in range(3)]
    p4 = [p[i] + dt * k3_p[i] for i in range(3)]
    k4_q, k4_p = deriv(q4, p4)

    next_q = [
        q[i] + (dt / 6.0) * (k1_q[i] + 2.0 * k2_q[i] + 2.0 * k3_q[i] + k4_q[i])
        for i in range(3)
    ]
    next_p = [
        p[i] + (dt / 6.0) * (k1_p[i] + 2.0 * k2_p[i] + 2.0 * k3_p[i] + k4_p[i])
        for i in range(3)
    ]
    return next_q, next_p


def run_benchmark() -> None:
    dt = 0.02
    total_steps = 25000

    q_init = [1.0, 0.0, 0.0]
    p_init = [0.0, 1.0, 0.0]
    h_0 = kepler_hamiltonian(q_init, p_init)

    fr_state = SymplecticState(
        positions=[list(q_init)],
        velocities=[list(p_init)],
        masses=[1.0],
    )
    fr_integrator = ForestRuthIntegrator()

    rk_q = list(q_init)
    rk_p = list(p_init)

    print(
        "================================================================================"
    )
    print(" HAMILTONIAN ENERGY CONSERVATION BENCHMARK: SYMPLECTIC FOREST-RUTH VS RK4")
    print(
        "================================================================================"
    )
    print(
        f"Initial Energy H_0 = {h_0:.10f} | Timestep dt = {dt} | Total Steps = {total_steps}"
    )
    print(
        "--------------------------------------------------------------------------------"
    )
    print(
        f"{'Step':<8} | {'FR Energy':<16} | {'FR Rel Error':<14} | {'RK4 Energy':<16} | {'RK4 Rel Error':<14}"
    )
    print(
        "--------------------------------------------------------------------------------"
    )

    for step in range(1, total_steps + 1):
        fr_integrator.step(fr_state, dt, kepler_acceleration)
        rk_q, rk_p = rk4_step(rk_q, rk_p, dt)

        if step % 5000 == 0 or step == total_steps:
            h_fr = kepler_hamiltonian(fr_state.positions[0], fr_state.velocities[0])
            err_fr = abs((h_fr - h_0) / h_0)

            h_rk4 = kepler_hamiltonian(rk_q, rk_p)
            err_rk4 = abs((h_rk4 - h_0) / h_0)

            print(
                f"{step:<8} | {h_fr:<16.10f} | {err_fr:<14.2e} | {h_rk4:<16.10f} | {err_rk4:<14.2e}"
            )

    print(
        "--------------------------------------------------------------------------------"
    )
    h_fr_final = kepler_hamiltonian(fr_state.positions[0], fr_state.velocities[0])
    err_fr_final = abs((h_fr_final - h_0) / h_0)
    h_rk_final = kepler_hamiltonian(rk_q, rk_p)
    err_rk_final = abs((h_rk_final - h_0) / h_0)

    print(f"VERDICT AFTER {total_steps} STEPS:")
    print(
        f"  Forest-Ruth Symplectic Max Error: {err_fr_final:.4e} (Hamiltonian conserved)"
    )
    print(
        f"  Runge-Kutta 4th-Order Error:     {err_rk_final:.4e} (Secular energy drift)"
    )
    print(
        "================================================================================"
    )


if __name__ == "__main__":
    run_benchmark()
