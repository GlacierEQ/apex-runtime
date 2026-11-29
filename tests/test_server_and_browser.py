from __future__ import annotations

import json
import threading
import time
import unittest
import urllib.request
from http.server import HTTPServer

from apex_runtime.memory.store import BiTemporalMemoryStore
from apex_runtime.server.app import run_apex_server


class TestServerEndpoints(unittest.TestCase):
    server_thread: threading.Thread
    server: HTTPServer
    store: BiTemporalMemoryStore
    port: int = 8099
    base_url: str = f"http://127.0.0.1:{port}"

    @classmethod
    def setUpClass(cls) -> None:
        cls.store = BiTemporalMemoryStore()
        cls.store.record_event("BOOT", "TEST_SUITE", {"status": "ok"})
        cls.server = run_apex_server(port=cls.port, store=cls.store)
        cls.server_thread = threading.Thread(
            target=cls.server.serve_forever, daemon=True
        )
        cls.server_thread.start()
        time.sleep(0.2)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.store.close()

    def test_http_get_index(self) -> None:
        req = urllib.request.Request(f"{self.base_url}/")
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            content = resp.read().decode("utf-8")
            self.assertIn("APEX RUNTIME STATE — Cockpit", content)
            self.assertIn("Symplectic Physics Engine", content)
            self.assertIn("Chemistry &amp; Stoichiometry", content)

    def test_http_api_status(self) -> None:
        req = urllib.request.Request(f"{self.base_url}/api/status")
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(data["runtime"], "APEX_RUNTIME_STATE")
            self.assertEqual(data["tier"], "E0")
            self.assertIn("algorithms", data["modules"])

    def test_http_api_orbital(self) -> None:
        req = urllib.request.Request(f"{self.base_url}/api/physics/orbital")
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data["conserved"])
            self.assertLess(data["energy_drift"], 1e-5)
            self.assertGreater(len(data["trajectory"]), 10)

    def test_http_api_wave(self) -> None:
        req = urllib.request.Request(f"{self.base_url}/api/physics/wave")
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertLessEqual(data["cfl"], 1.0)
            self.assertEqual(len(data["final_amplitudes"]), 101)

    def test_http_api_chemistry_balance(self) -> None:
        payload = json.dumps({"equation": "Fe + H2SO4 -> Fe2(SO4)3 + H2"}).encode(
            "utf-8"
        )
        req = urllib.request.Request(
            f"{self.base_url}/api/chemistry/balance",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data["conserved"])
            self.assertEqual(
                data["balanced_equation"], "2Fe + 3H2SO4 -> Fe2(SO4)3 + 3H2"
            )
            self.assertLess(data["mass_delta"], 1e-9)

    def test_http_api_memory_events(self) -> None:
        req = urllib.request.Request(f"{self.base_url}/api/memory/events")
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data["chain_valid"])
            self.assertGreaterEqual(data["events_count"], 1)


if __name__ == "__main__":
    unittest.main()
