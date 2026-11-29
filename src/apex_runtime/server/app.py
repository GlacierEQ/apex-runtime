from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from apex_runtime.algorithms.geometry import Point2D, compute_convex_hull
from apex_runtime.chemistry.stoichiometry import balance_reaction
from apex_runtime.habits.ledger import HabitLedger
from apex_runtime.memory.store import BiTemporalMemoryStore
from apex_runtime.physics.orbital import NBodySystem, OrbitalBody
from apex_runtime.physics.wave import WaveSolver1D

STATIC_DIR = Path(__file__).parent / "static"


class ApexServerHandler(BaseHTTPRequestHandler):
    store: BiTemporalMemoryStore | None = None
    habit_ledger: HabitLedger | None = None

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_json(self, status_code: int, data: dict[str, Any]) -> None:
        payload = json.dumps(data, indent=2).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(payload)

    def _serve_file(self, file_path: Path, content_type: str) -> None:
        if not file_path.is_file():
            self.send_error(404, f"File Not Found: {file_path.name}")
            return
        content = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            self._serve_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
        elif path == "/static/app.js":
            self._serve_file(
                STATIC_DIR / "app.js", "application/javascript; charset=utf-8"
            )
        elif path == "/static/style.css":
            self._serve_file(STATIC_DIR / "style.css", "text/css; charset=utf-8")
        elif path == "/api/status":
            self._handle_api_status()
        elif path == "/api/physics/orbital":
            self._handle_api_orbital()
        elif path == "/api/physics/wave":
            self._handle_api_wave()
        elif path == "/api/algorithms/hull":
            self._handle_api_hull()
        elif path == "/api/memory/events":
            self._handle_api_memory_events()
        elif path == "/api/habits/compliance":
            self._handle_api_habits()
        else:
            self._send_json(404, {"error": f"Endpoint not found: {path}"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/chemistry/balance":
            content_length = int(self.headers.get("Content-Length", 0))
            raw_body = self.rfile.read(content_length).decode("utf-8")
            try:
                payload = json.loads(raw_body)
                equation = payload.get("equation", "")
                result = balance_reaction(equation)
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
                        "conserved": result.mass_conservation_delta < 1e-9,
                    },
                )
            except (ValueError, KeyError, json.JSONDecodeError) as err:
                self._send_json(400, {"error": str(err)})
        else:
            self._send_json(404, {"error": f"Endpoint not found: {path}"})

    def _handle_api_status(self) -> None:
        self._send_json(
            200,
            {
                "runtime": "APEX_RUNTIME_STATE",
                "version": "1.0.0",
                "tier": "E0",
                "modules": {
                    "algorithms": "ONLINE (FFT, Simplex, Dinic Flow, Hull, DPLL SAT)",
                    "physics": "ONLINE (Symplectic N-body, 6-DOF Rigid, Wave FDTD)",
                    "chemistry": "ONLINE (Formula Parser, Gaussian Stoichiometry, Kinetics)",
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
        store = self.store or BiTemporalMemoryStore()
        cursor = store.conn.cursor()
        cursor.execute("SELECT * FROM episodic_events ORDER BY id DESC LIMIT 20;")
        events = [dict(r) for r in cursor.fetchall()]
        valid_chain = store.verify_event_chain()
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
    port: int = 8088, store: BiTemporalMemoryStore | None = None
) -> HTTPServer:
    ApexServerHandler.store = store or BiTemporalMemoryStore()
    ApexServerHandler.habit_ledger = HabitLedger()
    server = HTTPServer(("127.0.0.1", port), ApexServerHandler)
    return server
