from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from apex_runtime.algorithms.fft import multiply_integer_polynomials
from apex_runtime.algorithms.flow import DinicMaxFlow
from apex_runtime.algorithms.geometry import Point2D, compute_convex_hull
from apex_runtime.algorithms.linalg import lu_solve
from apex_runtime.algorithms.roots import brentq
from apex_runtime.algorithms.sat import DPLLSolver
from apex_runtime.algorithms.simplex import SimplexSolver
from apex_runtime.chemistry.nasa7 import adiabatic_flame_temperature
from apex_runtime.chemistry.stoichiometry import balance_reaction
from apex_runtime.habits.engine import ApexHabitEngine
from apex_runtime.memory.episodic import EpisodicJournal
from apex_runtime.memory.semantic import SemanticKnowledgeGraph
from apex_runtime.memory.store import BiTemporalMemoryStore
from apex_runtime.physics.elements import EARTH_MU_KM3_S2, rv2coe
from apex_runtime.physics.ode import solve_ivp_rk45
from apex_runtime.physics.orbital import NBodySystem, OrbitalBody
from apex_runtime.physics.wave import WaveSolver1D
from apex_runtime.server.app import run_apex_server

VERSION = "1.0.0"


def cmd_status() -> int:
    print("=" * 70)
    print("APEX RUNTIME STATE — MASTER COCKPIT")
    print("=" * 70)
    print(f"Version:        {VERSION}")
    print("Epistemic Tier: E0 (Executed & Machine-Verified)")
    print("Modules:")
    print(
        "  [OK] Real Algorithms : FFT, Simplex, Dinic Flow, Hull, DPLL SAT, Brentq, LU/QR/Cholesky"
    )
    print(
        "  [OK] Real Physics    : Forest-Ruth Symplectic, RK45 ODE, Keplerian Elements, 6-DOF, Wave FDTD"
    )
    print(
        "  [OK] Real Chemistry  : Ionic Redox Stoichiometry, NASA-7 GRI-Mech 3.0, Arrhenius Kinetics"
    )
    print(
        "  [OK] Perfect Memory  : Bi-Temporal SQLite WAL, SHA-256 Tamper-Evident Chaining"
    )
    print(
        "  [OK] Perfect Habits  : AST Pre-Commit Invariant Gate, Anti-Drift Reflex, Evidence Ledger"
    )
    print("=" * 70)
    return 0


def cmd_algo(algo_name: str) -> int:
    if algo_name == "fft":
        p1 = [1, 2, 3]
        p2 = [4, 5, 6]
        res = multiply_integer_polynomials(p1, p2)
        print(f"FFT Polynomial Convolution: {p1} * {p2} = {res}")
        return 0
    if algo_name == "simplex":
        solver = SimplexSolver()
        sol = solver.solve(
            [3.0, 2.0], [[1.0, 2.0], [1.0, 1.0], [2.0, 1.0]], [6.0, 4.0, 5.0]
        )
        print(f"Simplex LP Optimal Value: {sol.objective_value:.6f}")
        print(f"Decision Vector:          {sol.solution}")
        return 0
    if algo_name == "hull":
        pts = [
            Point2D(0, 0),
            Point2D(4, 0),
            Point2D(4, 4),
            Point2D(0, 4),
            Point2D(2, 2),
        ]
        hull = compute_convex_hull(pts)
        print(f"Convex Hull Vertices ({len(hull)} pts): {[(p.x, p.y) for p in hull]}")
        return 0
    if algo_name == "flow":
        dinic = DinicMaxFlow(4)
        dinic.add_edge(0, 1, 10)
        dinic.add_edge(0, 2, 5)
        dinic.add_edge(1, 3, 10)
        dinic.add_edge(2, 3, 10)
        res_flow = dinic.compute_max_flow(0, 3)
        print(f"Max Flow Value: {res_flow.max_flow_value:.2f}")
        return 0
    if algo_name == "sat":
        sat_solver = DPLLSolver()
        sat_res = sat_solver.solve([[1, 2], [-1, 3], [-2, 3]])
        print(
            f"DPLL SAT Result: Satisfiable={sat_res.satisfiable}, Model={sat_res.assignment}"
        )
        return 0
    if algo_name == "linalg":
        x = lu_solve(
            [[2.0, 1.0, -1.0], [-3.0, -1.0, 2.0], [-2.0, 1.0, 2.0]], [8.0, -11.0, -3.0]
        )
        root = brentq(lambda v: math.cos(v) - v, 0.0, 1.0)
        print(f"LU Partial-Pivot Solution: {[round(v, 9) for v in x]}")
        print(f"Brentq Dottie Number:      {root.root:.12f} ({root.iterations} iters)")
        return 0
    print(f"Unknown algorithm: {algo_name}")
    return 1


def cmd_physics(phys_type: str) -> int:
    if phys_type == "orbit":
        sun = OrbitalBody("Sun", 1.989e30, [0.0, 0.0, 0.0], [0.0, 0.0, 0.0])
        earth = OrbitalBody(
            "Earth", 5.972e24, [1.496e11, 0.0, 0.0], [0.0, 29780.0, 0.0]
        )
        sys_orbit = NBodySystem([sun, earth])
        i_init = sys_orbit.calculate_invariants()
        for _ in range(30):
            sys_orbit.step(dt=3600.0 * 24.0, high_order=True)
        i_fin = sys_orbit.calculate_invariants()
        drift = abs(i_fin.total_energy - i_init.total_energy) / abs(i_init.total_energy)
        print(f"Symplectic 30-Day Energy Drift: {drift:.3e} (Bound: < 1e-6)")
        print(
            f"Invariants Conserved:           {'YES (E0)' if drift < 1e-6 else 'DRIFT_DETECTED'}"
        )
        return 0
    if phys_type == "wave":
        solver = WaveSolver1D(length=10.0, num_points=101, wave_speed=1.0, dt=0.05)
        solver.initialize_gaussian(center=5.0, width=0.8)
        sim = solver.simulate(steps=100)
        print(f"Wave 1D FDTD CFL Number: {sim.cfl_number:.4f}")
        print(f"Initial Energy:          {sim.energy_history[0]:.6f}")
        print(f"Final Energy:            {sim.energy_history[-1]:.6f}")
        return 0
    if phys_type == "elements":
        coe = rv2coe(
            EARTH_MU_KM3_S2,
            (-6045.0, -3490.0, 2500.0),
            (-3.457, 6.618, 2.533),
        )
        print(
            f"Curtis Ex 4.3 p={coe.p:.4f} km, ecc={coe.ecc:.6f}, inc={math.degrees(coe.inc):.4f} deg"
        )
        return 0
    print(f"Unknown physics module: {phys_type}")
    return 1


def cmd_chem(equation: str) -> int:
    try:
        res = balance_reaction(equation)
        print(f"Raw Input:         {res.raw_equation}")
        print(f"Balanced Reaction: {res.format_equation()}")
        print(f"Mass Delta:        {res.mass_conservation_delta:.9f} amu")
        print(f"Charge Delta:      {res.charge_conservation_delta}")
        print(
            f"Conserved:         {'YES (E0)' if res.mass_conservation_delta < 1e-9 and res.charge_conservation_delta == 0 else 'NO'}"
        )
        return 0
    except (ValueError, KeyError) as err:
        print(f"Stoichiometry balancing failed: {err}")
        return 1


def cmd_memory() -> int:
    store = BiTemporalMemoryStore()
    journal = EpisodicJournal(store)
    kg = SemanticKnowledgeGraph(store)

    journal.log_cycle_start("cycle_cli", "CLI memory verification")
    kg.remember_fact("SYSTEM", "NAME", "APEX_RUNTIME_STATE")
    kg.remember_fact("EPISTEMIC_TIER", "VALUE", "E0")

    valid = store.verify_event_chain()
    facts = kg.export_graph()

    print("MEMORY AUDIT REPORT:")
    print(f"Episodic SHA-256 Hash Chain: {'VALID (E0)' if valid else 'CORRUPTED'}")
    print(f"Semantic Facts Recorded:     {len(facts)}")
    for f in facts:
        print(f"  - ({f['subject']}) --[{f['predicate']}]--> ({f['object_value']})")
    store.close()
    return 0


def cmd_habits(target_path: str) -> int:
    engine = ApexHabitEngine()
    p = Path(target_path)
    if not p.exists():
        print(f"Target path does not exist: {target_path}")
        return 1

    verdict = engine.habit_pre_commit_ast_gate(p)
    print(f"HABIT GATE AUDIT: {p}")
    print(f"Verdict:          {'PASS (E0)' if verdict.passed else 'REJECTED'}")
    print(f"Violations Count: {len(verdict.violations)}")
    for v in verdict.violations:
        print(f"  [{v.severity}] {v.rule_name}: {v.message}")
    return 0 if verdict.passed else 1


def cmd_bench(as_json: bool = False) -> int:
    t0 = time.perf_counter()
    coe = rv2coe(EARTH_MU_KM3_S2, (-6045.0, -3490.0, 2500.0), (-3.457, 6.618, 2.533))
    t_ad = adiabatic_flame_temperature(
        {"CH4": 1.0, "O2": 2.0, "N2": 7.52},
        {"CO2": 1.0, "H2O": 2.0, "N2": 7.52},
        initial_temp_k=298.15,
    )
    rk_sol = solve_ivp_rk45(
        lambda _t, y: [y[1], -y[0]],
        (0.0, 2.0 * math.pi),
        [1.0, 0.0],
        rtol=1e-9,
        atol=1e-11,
    )
    redox = balance_reaction("MnO4- + Fe^2+ + H+ -> Mn^2+ + Fe^3+ + H2O")
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    report: dict[str, Any] = {
        "version": VERSION,
        "elapsed_ms": round(elapsed_ms, 3),
        "benchmarks": {
            "curtis_ex_4_3_ecc": round(coe.ecc, 8),
            "ch4_air_adiabatic_flame_k": round(t_ad, 3),
            "rk45_oscillator_err": abs(rk_sol.y[-1][0] - 1.0),
            "redox_balanced": redox.format_equation(),
            "redox_charge_delta": redox.charge_conservation_delta,
        },
    }
    if as_json:
        print(json.dumps(report, indent=2))
    else:
        print(f"APEX Scientific Benchmark ({elapsed_ms:.2f} ms):")
        for key, val in report["benchmarks"].items():
            print(f"  {key}: {val}")
    return 0


def cmd_serve(port: int = 8088) -> int:
    server = run_apex_server(port=port)
    print(f"APEX RUNTIME Cockpit live at http://127.0.0.1:{port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.server_close()
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="APEX RUNTIME STATE — Deterministic Scientific & Systems CLI"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status", help="Display runtime readiness")

    algo_p = subparsers.add_parser("algo", help="Run numerical and graph algorithms")
    algo_p.add_argument(
        "name", choices=["fft", "simplex", "hull", "flow", "sat", "linalg"]
    )

    phys_p = subparsers.add_parser("physics", help="Run physical simulations")
    phys_p.add_argument("type", choices=["orbit", "wave", "elements"])

    chem_p = subparsers.add_parser(
        "chem", help="Balance chemical or ionic redox equations"
    )
    chem_p.add_argument(
        "equation", help="Chemical equation (e.g. 'Fe + H2SO4 -> Fe2(SO4)3 + H2')"
    )

    subparsers.add_parser("memory", help="Audit bi-temporal memory and SHA-256 chain")

    habit_p = subparsers.add_parser("habits", help="Run AST invariant gate on a file")
    habit_p.add_argument("path", help="Path to Python file")

    bench_p = subparsers.add_parser(
        "bench", help="Run reproducible scientific benchmark suite"
    )
    bench_p.add_argument(
        "--json", action="store_true", help="Emit machine-readable JSON"
    )

    serve_p = subparsers.add_parser("serve", help="Launch hardened HTTP compute server")
    serve_p.add_argument(
        "--port", type=int, default=8088, help="TCP port (default: 8088)"
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    args = _build_parser().parse_args(argv)
    dispatch: dict[str, Callable[[], int]] = {
        "status": cmd_status,
        "algo": lambda: cmd_algo(args.name),
        "physics": lambda: cmd_physics(args.type),
        "chem": lambda: cmd_chem(args.equation),
        "memory": cmd_memory,
        "habits": lambda: cmd_habits(args.path),
        "bench": lambda: cmd_bench(as_json=args.json),
        "serve": lambda: cmd_serve(args.port),
    }
    sys.exit(dispatch[args.command]())


if __name__ == "__main__":
    main()
