from __future__ import annotations

import json
import math
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from apex_runtime.algorithms.geometry import Point2D, compute_convex_hull
from apex_runtime.algorithms.linalg import lu_solve
from apex_runtime.chemistry.nasa7 import (
    adiabatic_flame_temperature,
    reaction_thermo_nasa7,
)
from apex_runtime.chemistry.stoichiometry import balance_reaction
from apex_runtime.habits.ledger import HabitLedger
from apex_runtime.memory.store import BiTemporalMemoryStore
from apex_runtime.physics.elements import rv2coe
from apex_runtime.physics.orbital import NBodySystem, OrbitalBody
from apex_runtime.physics.transfers import lambert_vallado
from apex_runtime.physics.wave import WaveSolver1D

STATIC_DIR = Path(__file__).parent / "static"
DEFAULT_MAX_BODY_BYTES = 1048576
MAX_LINEAR_SOLVE_DIM = 64


def _reject_non_finite_constant(token: str) -> Any:
    raise ValueError(f"Non-standard JSON constant not permitted: {token}")


def _is_finite_float(val: float) -> bool:
    return math.isfinite(val)


def _allowed_cors_origins() -> set[str]:
    raw = os.environ.get("APEX_CORS_ORIGINS", "")
    return {item.strip() for item in raw.split(",") if item.strip()}


def _max_body_bytes() -> int:
    raw = os.environ.get("APEX_MAX_BODY_BYTES", str(DEFAULT_MAX_BODY_BYTES))
    try:
        parsed = int(raw)
        return parsed if parsed > 0 else DEFAULT_MAX_BODY_BYTES
    except ValueError:
        return DEFAULT_MAX_BODY_BYTES


def _as_float_vec3(raw: Any, field: str) -> tuple[float, float, float]:
    if not isinstance(raw, list) or len(raw) != 3:
        raise ValueError(f"Field '{field}' must be a 3-element numeric list")
    return (float(raw[0]), float(raw[1]), float(raw[2]))


def _as_species_map(raw: Any, field: str) -> dict[str, float]:
    if not isinstance(raw, dict) or not raw:
        raise ValueError(f"Field '{field}' must be a non-empty species-to-moles object")
    return {str(k): float(v) for k, v in raw.items()}


class ApexServerHandler(BaseHTTPRequestHandler):
    store: BiTemporalMemoryStore | None = None
    habit_ledger: HabitLedger | None = None

    def log_message(self, format: str, *args: Any) -> None:
        return None

    def _send_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; object-src 'none'",
        )
        self.send_header(
            "Permissions-Policy",
            "geolocation=(), camera=(), microphone=()",
        )
        origin = self.headers.get("Origin")
        if origin and origin in _allowed_cors_origins():
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")

    def _send_json(self, status_code: int, data: dict[str, Any]) -> None:
        payload = json.dumps(data, indent=2, allow_nan=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(payload)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._send_security_headers()
        origin = self.headers.get("Origin")
        if origin and origin in _allowed_cors_origins():
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _serve_file(self, file_path: Path, content_type: str) -> None:
        if not file_path.is_file():
            self._send_json(404, {"error": f"File Not Found: {file_path.name}"})
            return
        content = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(content)

    def _read_json_body(self) -> tuple[int, dict[str, Any] | None]:
        raw_len = self.headers.get("Content-Length", "0")
        try:
            content_length = int(raw_len)
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length header"})
            return 400, None
        if content_length < 0:
            self._send_json(400, {"error": "Negative Content-Length header"})
            return 400, None
        if content_length > _max_body_bytes():
            self._send_json(
                413, {"error": "Request payload exceeds maximum allowed size"}
            )
            return 413, None
        try:
            raw_body = self.rfile.read(content_length).decode("utf-8")
            payload = json.loads(raw_body, parse_constant=_reject_non_finite_constant)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as err:
            self._send_json(400, {"error": f"Malformed JSON payload: {err}"})
            return 400, None
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "JSON body must be an object"})
            return 400, None
        return 200, payload

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        static_routes = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/index.html": ("index.html", "text/html; charset=utf-8"),
            "/static/app.js": ("app.js", "application/javascript; charset=utf-8"),
            "/static/style.css": ("style.css", "text/css; charset=utf-8"),
        }
        if path in static_routes:
            name, mime = static_routes[path]
            self._serve_file(STATIC_DIR / name, mime)
            return

        get_routes = {
            "/healthz": self._handle_healthz,
            "/api/status": self._handle_api_status,
            "/api/physics/orbital": self._handle_api_orbital,
            "/api/physics/wave": self._handle_api_wave,
            "/api/algorithms/hull": self._handle_api_hull,
            "/api/memory/events": self._handle_api_memory_events,
            "/api/habits/compliance": self._handle_api_habits,
        }
        handler = get_routes.get(path)
        if handler is not None:
            handler()
        else:
            self._send_json(404, {"error": f"Endpoint not found: {path}"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        post_routes = {
            "/api/chemistry/balance": self._handle_post_chemistry_balance,
            "/api/chemistry/flame": self._handle_post_chemistry_flame,
            "/api/physics/elements": self._handle_post_physics_elements,
            "/api/physics/lambert": self._handle_post_physics_lambert,
            "/api/algorithms/linear-solve": self._handle_post_linear_solve,
        }
        handler = post_routes.get(path)
        if handler is None:
            self._send_json(404, {"error": f"Endpoint not found: {path}"})
            return
        status, payload = self._read_json_body()
        if status != 200 or payload is None:
            return
        try:
            handler(payload)
        except (ValueError, KeyError, TypeError, ZeroDivisionError) as err:
            self._send_json(400, {"error": str(err)})

    def _handle_healthz(self) -> None:
        ephemeral = self.store is None
        store = self.store or BiTemporalMemoryStore()
        try:
            valid = store.verify_event_chain()
        finally:
            if ephemeral:
                store.close()
        self._send_json(
            200,
            {
                "status": "ok",
                "version": "1.0.0",
                "db_chain_valid": valid,
            },
        )

    def _handle_post_chemistry_balance(self, payload: dict[str, Any]) -> None:
        equation = str(payload.get("equation", ""))
        reject_under = bool(payload.get("reject_underdetermined", False))
        result = balance_reaction(equation, reject_underdetermined=reject_under)
        self._send_json(
            200,
            {
                "raw_equation": equation,
                "balanced_equation": result.format_equation(),
                "reactants": result.reactants,
                "products": result.products,
                "reactant_coefficients": result.reactant_coefficients,
                "product_coefficients": result.product_coefficients,
                "mass_delta": result.mass_conservation_delta,
                "charge_delta": result.charge_conservation_delta,
                "conserved": result.mass_conservation_delta < 1e-9
                and result.charge_conservation_delta == 0,
            },
        )

    def _handle_post_chemistry_flame(self, payload: dict[str, Any]) -> None:
        reactants = _as_species_map(payload.get("reactants"), "reactants")
        products = _as_species_map(payload.get("products"), "products")
        initial_temp = float(payload.get("initial_temp_k", 298.15))
        t_ad = adiabatic_flame_temperature(
            reactants, products, initial_temp_k=initial_temp
        )
        rxn = reaction_thermo_nasa7(reactants, products, initial_temp)
        self._send_json(
            200,
            {
                "initial_temp_k": initial_temp,
                "adiabatic_flame_temp_k": t_ad,
                "delta_h_j_mol": rxn.delta_h_j_mol,
                "delta_g_j_mol": rxn.delta_g_j_mol,
                "equilibrium_constant_kp": rxn.equilibrium_constant_kp,
            },
        )

    def _handle_post_physics_elements(self, payload: dict[str, Any]) -> None:
        mu = float(payload["mu"])
        r_vec = _as_float_vec3(payload.get("r"), "r")
        v_vec = _as_float_vec3(payload.get("v"), "v")
        coe = rv2coe(mu, r_vec, v_vec)
        sma: float | None = (
            None if not _is_finite_float(coe.semi_major_axis) else coe.semi_major_axis
        )
        self._send_json(
            200,
            {
                "p": coe.p,
                "semi_major_axis": sma,
                "ecc": coe.ecc,
                "inc_rad": coe.inc,
                "raan_rad": coe.raan,
                "argp_rad": coe.argp,
                "nu_rad": coe.nu,
            },
        )

    def _handle_post_physics_lambert(self, payload: dict[str, Any]) -> None:
        raw_mu = payload["mu"]
        raw_tof = payload["tof"]
        if isinstance(raw_mu, bool) or isinstance(raw_tof, bool):
            raise ValueError("Fields 'mu' and 'tof' must be numeric")
        mu = float(raw_mu)
        tof = float(raw_tof)
        r1 = _as_float_vec3(payload.get("r1"), "r1")
        r2 = _as_float_vec3(payload.get("r2"), "r2")
        raw_prograde = payload.get("prograde", True)
        if not isinstance(raw_prograde, bool):
            raise ValueError("Field 'prograde' must be a boolean")
        sol = lambert_vallado(mu, r1, r2, tof, prograde=raw_prograde)
        self._send_json(
            200,
            {
                "v1": list(sol.v1),
                "v2": list(sol.v2),
                "psi": sol.psi,
                "iterations": sol.iterations,
            },
        )

    def _handle_post_linear_solve(self, payload: dict[str, Any]) -> None:
        matrix = payload.get("matrix")
        rhs = payload.get("rhs")
        if not isinstance(matrix, list) or not isinstance(rhs, list):
            raise ValueError("Fields 'matrix' and 'rhs' must be lists")
        if len(matrix) > MAX_LINEAR_SOLVE_DIM:
            raise ValueError(
                f"Matrix dimension {len(matrix)} exceeds maximum limit {MAX_LINEAR_SOLVE_DIM}"
            )
        sol = lu_solve(matrix, rhs)
        self._send_json(200, {"solution": sol})

    def _handle_api_status(self) -> None:
        self._send_json(
            200,
            {
                "runtime": "APEX_RUNTIME_STATE",
                "version": "1.0.0",
                "tier": "E0",
                "modules": {
                    "algorithms": "ONLINE (FFT, Simplex, Dinic, Hull, SAT, Brentq, LU/QR/Cholesky)",
                    "physics": "ONLINE (Symplectic N-body, RK45 ODE, Keplerian Elements, Lambert/Hohmann/J2 Transfers, 6-DOF, Wave FDTD)",
                    "chemistry": "ONLINE (Ionic Redox Stoichiometry, NASA-7 GRI-Mech 3.0, Stiff Rosenbrock23 Kinetics)",
                    "memory": "ONLINE (Bi-Temporal SQLite WAL, SHA-256 Hash Chain)",
                    "habits": "ONLINE (AST Pre-Commit Gate, Anti-Drift Reflex)",
                },
            },
        )

    def _handle_api_orbital(self) -> None:
        sun = OrbitalBody("Sun", 1.989e30, [0.0, 0.0, 0.0], [0.0, 0.0, 0.0])
        earth = OrbitalBody(
            "Earth", 5.972e24, [1.496e11, 0.0, 0.0], [0.0, 29780.0, 0.0]
        )
        moon = OrbitalBody(
            "Moon",
            7.342e22,
            [1.496e11 + 3.844e8, 0.0, 0.0],
            [0.0, 29780.0 + 1022.0, 0.0],
        )
        system = NBodySystem(bodies=[sun, earth, moon])

        trajectory: list[dict[str, Any]] = []
        inv_initial = system.calculate_invariants()
        dt = 3600.0 * 12.0

        for _ in range(60):
            system.step(dt=dt, high_order=True)
            snapshot = {
                "time": system.state.time,
                "bodies": [
                    {
                        "name": system.body_names[i],
                        "x": system.state.positions[i][0],
                        "y": system.state.positions[i][1],
                    }
                    for i in range(len(system.body_names))
                ],
            }
            trajectory.append(snapshot)

        inv_final = system.calculate_invariants()
        drift = abs(inv_final.total_energy - inv_initial.total_energy) / abs(
            inv_initial.total_energy
        )

        self._send_json(
            200,
            {
                "steps": len(trajectory),
                "energy_drift": drift,
                "conserved": drift < 1e-5,
                "trajectory": trajectory,
            },
        )

    def _handle_api_wave(self) -> None:
        solver = WaveSolver1D(length=10.0, num_points=101, wave_speed=1.0, dt=0.05)
        solver.initialize_gaussian(center=5.0, width=0.8, amplitude=1.0)
        res = solver.simulate(steps=80)
        self._send_json(
            200,
            {
                "dx": res.dx,
                "dt": res.dt,
                "cfl": res.cfl_number,
                "final_amplitudes": res.final_amplitudes,
                "energy_initial": res.energy_history[0],
                "energy_final": res.energy_history[-1],
            },
        )

    def _handle_api_hull(self) -> None:
        pts = [
            Point2D(10.0, 10.0),
            Point2D(90.0, 10.0),
            Point2D(90.0, 90.0),
            Point2D(10.0, 90.0),
            Point2D(50.0, 50.0),
            Point2D(30.0, 70.0),
            Point2D(70.0, 30.0),
        ]
        hull = compute_convex_hull(pts)
        self._send_json(
            200,
            {
                "input_points": [{"x": p.x, "y": p.y} for p in pts],
                "hull_points": [{"x": p.x, "y": p.y} for p in hull],
            },
        )

    def _handle_api_memory_events(self) -> None:
        ephemeral = self.store is None
        store = self.store or BiTemporalMemoryStore()
        try:
            cursor = store.conn.cursor()
            cursor.execute("SELECT * FROM episodic_events ORDER BY id DESC LIMIT 20;")
            events = [dict(r) for r in cursor.fetchall()]
            valid_chain = store.verify_event_chain()
        finally:
            if ephemeral:
                store.close()
        self._send_json(
            200,
            {
                "chain_valid": valid_chain,
                "events_count": len(events),
                "events": events,
            },
        )

    def _handle_api_habits(self) -> None:
        ledger = self.habit_ledger or HabitLedger()
        stats = ledger.get_compliance_stats()
        self._send_json(
            200,
            {
                "total_runs": stats["total_runs"],
                "compliance_rate": stats["compliance_rate"],
                "active_habits": [
                    "PRE_COMMIT_AST_GATE",
                    "ANTI_DRIFT_GATE",
                    "EVIDENCE_FIRST_HYGIENE",
                ],
            },
        )


def run_apex_server(
    port: int = 8088,
    store: BiTemporalMemoryStore | None = None,
    host: str = "127.0.0.1",
) -> HTTPServer:
    ApexServerHandler.store = store or BiTemporalMemoryStore()
    ApexServerHandler.habit_ledger = HabitLedger()
    return HTTPServer((host, port), ApexServerHandler)
