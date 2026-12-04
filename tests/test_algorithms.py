from __future__ import annotations

import unittest

from apex_runtime.algorithms.fft import (
    cooley_tukey_fft,
    multiply_integer_polynomials,
)
from apex_runtime.algorithms.flow import DinicMaxFlow
from apex_runtime.algorithms.geometry import (
    Point2D,
    compute_convex_hull,
    compute_polygon_area,
    do_segments_intersect,
)
from apex_runtime.algorithms.sat import DPLLSolver
from apex_runtime.algorithms.simplex import SimplexSolver


class TestRealAlgorithms(unittest.TestCase):
    def test_fft_and_polynomial_multiplication(self) -> None:
        p1 = [1, 2, 3]
        p2 = [4, 5, 6]
        res = multiply_integer_polynomials(p1, p2)
        expected = [4, 13, 28, 27, 18]
        self.assertEqual(res, expected)

        signal = [1.0 + 0.0j, 2.0 + 0.0j, 3.0 + 0.0j, 4.0 + 0.0j]
        transformed = cooley_tukey_fft(signal, inverse=False)
        inversed = cooley_tukey_fft(transformed, inverse=True)
        for orig, recovered in zip(signal, inversed, strict=True):
            self.assertAlmostEqual(orig.real, recovered.real, places=7)
            self.assertAlmostEqual(orig.imag, recovered.imag, places=7)

    def test_simplex_solver_standard_lp(self) -> None:
        solver = SimplexSolver()
        c = [3.0, 2.0]
        a = [
            [1.0, 2.0],
            [1.0, 1.0],
            [2.0, 1.0],
        ]
        b = [6.0, 4.0, 5.0]

        res = solver.solve(c, a, b)
        self.assertTrue(res.is_optimal)
        self.assertFalse(res.is_unbounded)
        self.assertAlmostEqual(res.objective_value, 26.0 / 3.0, places=5)
        self.assertAlmostEqual(res.solution[0], 4.0 / 3.0, places=5)
        self.assertAlmostEqual(res.solution[1], 7.0 / 3.0, places=5)

    def test_convex_hull_and_geometry(self) -> None:
        pts = [
            Point2D(0.0, 0.0),
            Point2D(4.0, 0.0),
            Point2D(4.0, 4.0),
            Point2D(0.0, 4.0),
            Point2D(2.0, 2.0),
            Point2D(1.0, 1.0),
            Point2D(3.0, 1.0),
        ]
        hull = compute_convex_hull(pts)
        self.assertEqual(len(hull), 4)
        hull_coords = {(p.x, p.y) for p in hull}
        expected_coords = {(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)}
        self.assertEqual(hull_coords, expected_coords)

        area = compute_polygon_area(hull)
        self.assertAlmostEqual(area, 16.0, places=5)

        s1_a, s1_b = Point2D(0.0, 0.0), Point2D(4.0, 4.0)
        s2_a, s2_b = Point2D(0.0, 4.0), Point2D(4.0, 0.0)
        s3_a, s3_b = Point2D(5.0, 0.0), Point2D(5.0, 5.0)

        self.assertTrue(do_segments_intersect(s1_a, s1_b, s2_a, s2_b))
        self.assertFalse(do_segments_intersect(s1_a, s1_b, s3_a, s3_b))

    def test_dinic_max_flow_and_min_cut(self) -> None:
        dinic = DinicMaxFlow(node_count=6)
        dinic.add_edge(0, 1, 10.0)
        dinic.add_edge(0, 2, 10.0)
        dinic.add_edge(1, 2, 2.0)
        dinic.add_edge(1, 3, 4.0)
        dinic.add_edge(1, 4, 8.0)
        dinic.add_edge(2, 4, 9.0)
        dinic.add_edge(3, 5, 10.0)
        dinic.add_edge(4, 5, 10.0)

        result = dinic.compute_max_flow(source=0, sink=5)
        self.assertAlmostEqual(result.max_flow_value, 14.0, places=5)
        self.assertIn(0, result.source_partition)
        self.assertIn(5, result.sink_partition)

    def test_dpll_sat_solver(self) -> None:
        solver = DPLLSolver()
        sat_clauses = [
            [1, 2],
            [-1, 3],
            [-2, 3],
        ]
        res_sat = solver.solve(sat_clauses)
        self.assertTrue(res_sat.satisfiable)
        for clause in sat_clauses:
            clause_eval = any(
                res_sat.assignment[abs(lit)]
                if lit > 0
                else not res_sat.assignment[abs(lit)]
                for lit in clause
            )
            self.assertTrue(clause_eval)

        unsat_clauses = [
            [1],
            [-1],
        ]
        res_unsat = solver.solve(unsat_clauses)
        self.assertFalse(res_unsat.satisfiable)


if __name__ == "__main__":
    unittest.main()
