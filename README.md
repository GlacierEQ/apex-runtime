# Apex Runtime

Zero-dependency scientific computing, exact algorithms, bi-temporal SQLite memory, AST invariant gates, and a supervised HTTP/CLI runtime written in strictly typed Python (`mypy --strict`, McCabe complexity <= 15).

## Capabilities

- **Physics (`apex_runtime.physics`)**: Symplectic N-body integration (Velocity Verlet & 4th-order Forest-Ruth), 6-DOF quaternion rigid-body kinematics, and CFL-guarded 1D FDTD wave propagation.
- **Chemistry (`apex_runtime.chemistry`)**: Exact rational Gaussian-elimination stoichiometry over `fractions.Fraction`, IUPAC periodic table parser, Arrhenius reaction kinetics, and Gibbs thermodynamics.
- **Algorithms (`apex_runtime.algorithms`)**: Cooley-Tukey radix-2 FFT polynomial convolution, primal Simplex LP solver, Dinic blocking-flow max-flow/min-cut, Andrew's monotone-chain convex hull, and DPLL SAT solver.
- **Memory & Provenance (`apex_runtime.memory`)**: Bi-temporal SQLite WAL store with valid-time / transaction-time windows and SHA-256 tamper-evident episodic event chaining.
- **Systems & Quality Gates (`apex_runtime.systems`, `apex_runtime.habits`)**: POSIX process supervisor with exponential backoff and AST complexity/annotation/safety enforcement.
- **CLI & HTTP Cockpit (`apex_runtime.cli`, `apex_runtime.server`)**: Subcommand CLI and live JSON API server.

## Install

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/GlacierEQ/apex-runtime.git
cd apex-runtime
uv sync --locked
```

Copy `.env.example` to `.env` if overriding default server host, port, or database path.

## Run

```bash
uv run apex-runtime status
uv run apex-runtime physics orbit
uv run apex-runtime chem "Fe + H2SO4 -> Fe2(SO4)3 + H2"
uv run apex-runtime algo fft
uv run apex-runtime memory
uv run apex-runtime serve --port 8088
```

## Test, Lint, Type Check, Build

```bash
uv run ruff format --check src tests scripts
uv run ruff check src tests scripts
uv run mypy src/apex_runtime
uv run pytest --cov=apex_runtime --cov-report=term-missing
uv build
```

Or run every gate at once:

```bash
make check
```

## License

MIT — see [LICENSE](LICENSE).
