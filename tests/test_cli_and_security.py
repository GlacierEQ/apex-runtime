from __future__ import annotations

import json
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from apex_runtime.cli import (
    cmd_algo,
    cmd_bench,
    cmd_chem,
    cmd_habits,
    cmd_memory,
    cmd_physics,
    cmd_status,
)
from apex_runtime.memory.store import BiTemporalMemoryStore
from apex_runtime.server.app import run_apex_server


class TestCLIAndBenchmarks(unittest.TestCase):
    def test_cli_subcommands_execute_real_paths(self) -> None:
        self.assertEqual(cmd_status(), 0)
        for algo_name in ("fft", "simplex", "hull", "flow", "sat", "linalg"):
            self.assertEqual(cmd_algo(algo_name), 0)
        self.assertEqual(cmd_algo("unknown"), 1)

        for phys_name in ("orbit", "wave", "elements"):
            self.assertEqual(cmd_physics(phys_name), 0)
        self.assertEqual(cmd_physics("unknown"), 1)

        self.assertEqual(cmd_chem("MnO4- + Fe^2+ + H+ -> Mn^2+ + Fe^3+ + H2O"), 0)
        self.assertEqual(cmd_chem("not a reaction"), 1)
        self.assertEqual(cmd_memory(), 0)
        self.assertEqual(cmd_bench(as_json=True), 0)
        self.assertEqual(cmd_bench(as_json=False), 0)

        sample = (
            Path(__file__).parent.parent
            / "src"
            / "apex_runtime"
            / "physics"
            / "constants.py"
        )
        self.assertEqual(cmd_habits(str(sample)), 0)
        self.assertEqual(cmd_habits("/nonexistent/path/to/file.py"), 1)


class TestHardenedProductionAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = TemporaryDirectory()
        self.store = BiTemporalMemoryStore(Path(self.temp_dir.name) / "api.sqlite3")
        self.server = run_apex_server(port=0, store=self.store)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2.0)
        self.store.close()
        self.temp_dir.cleanup()

    def test_healthz_and_owasp_security_headers(self) -> None:
        with urlopen(f"{self.base_url}/healthz", timeout=3.0) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
            self.assertIn(
                "default-src 'self'", resp.headers.get("Content-Security-Policy", "")
            )
            self.assertNotEqual(resp.headers.get("Access-Control-Allow-Origin"), "*")
            body = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(body["status"], "ok")
            self.assertTrue(body["db_chain_valid"])

    def test_scientific_compute_endpoints(self) -> None:
        flame_req = Request(
            f"{self.base_url}/api/chemistry/flame",
            data=json.dumps(
                {
                    "reactants": {"CH4": 1.0, "O2": 2.0, "N2": 7.52},
                    "products": {"CO2": 1.0, "H2O": 2.0, "N2": 7.52},
                    "initial_temp_k": 298.15,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(flame_req, timeout=3.0) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertGreater(data["adiabatic_flame_temp_k"], 2250.0)
            self.assertLess(data["adiabatic_flame_temp_k"], 2370.0)

        elem_req = Request(
            f"{self.base_url}/api/physics/elements",
            data=json.dumps(
                {
                    "mu": 398600.4418,
                    "r": [-6045.0, -3490.0, 2500.0],
                    "v": [-3.457, 6.618, 2.533],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(elem_req, timeout=3.0) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertAlmostEqual(data["ecc"], 0.17121118, places=5)

        lin_req = Request(
            f"{self.base_url}/api/algorithms/linear-solve",
            data=json.dumps(
                {
                    "matrix": [[2.0, 1.0], [5.0, 7.0]],
                    "rhs": [11.0, 13.0],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(lin_req, timeout=3.0) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertAlmostEqual(data["solution"][0], 7.111111111, places=5)
            self.assertAlmostEqual(data["solution"][1], -3.222222222, places=5)

        lambert_req = Request(
            f"{self.base_url}/api/physics/lambert",
            data=json.dumps(
                {
                    "mu": 398600.4418,
                    "r1": [5000.0, 10000.0, 2100.0],
                    "r2": [-14600.0, 2500.0, 7000.0],
                    "tof": 3600.0,
                    "prograde": True,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(lambert_req, timeout=3.0) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertAlmostEqual(data["v1"][0], -5.99249503, places=4)
            self.assertAlmostEqual(data["v2"][0], -3.31245851, places=4)

    def test_security_abuse_cases_fail_closed(self) -> None:
        bad_json = Request(
            f"{self.base_url}/api/chemistry/balance",
            data=b"{not valid json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as ctx_bad:
            urlopen(bad_json, timeout=3.0)
        self.assertEqual(ctx_bad.exception.code, 400)

        oversized = Request(
            f"{self.base_url}/api/chemistry/balance",
            data=b"{}",
            headers={
                "Content-Type": "application/json",
                "Content-Length": "999999999",
            },
            method="POST",
        )
        with self.assertRaises(HTTPError) as ctx_big:
            urlopen(oversized, timeout=3.0)
        self.assertEqual(ctx_big.exception.code, 413)

        not_found = Request(f"{self.base_url}/api/nonexistent", method="GET")
        with self.assertRaises(HTTPError) as ctx_404:
            urlopen(not_found, timeout=3.0)
        self.assertEqual(ctx_404.exception.code, 404)

        bad_utf8 = Request(
            f"{self.base_url}/api/chemistry/balance",
            data=b"\xff\xfe",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as ctx_utf8:
            urlopen(bad_utf8, timeout=3.0)
        self.assertEqual(ctx_utf8.exception.code, 400)

        nan_json = Request(
            f"{self.base_url}/api/algorithms/linear-solve",
            data=b'{"matrix": [[NaN]], "rhs": [1.0]}',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as ctx_nan:
            urlopen(nan_json, timeout=3.0)
        self.assertEqual(ctx_nan.exception.code, 400)

        parabolic_req = Request(
            f"{self.base_url}/api/physics/elements",
            data=json.dumps(
                {"mu": 1.0, "r": [1.0, 0.0, 0.0], "v": [0.0, 1.0, 1.0]}
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(parabolic_req, timeout=3.0) as resp:
            self.assertEqual(resp.status, 200)
            body = json.loads(resp.read().decode("utf-8"))
            self.assertIsNone(body["semi_major_axis"])
            self.assertAlmostEqual(body["ecc"], 1.0, places=7)


if __name__ == "__main__":
    unittest.main()
