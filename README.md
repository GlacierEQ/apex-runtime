# Apex Runtime

Zero-dependency scientific computing, exact numerical algorithms, bi-temporal SQLite memory, AST invariant gates, and a hardened HTTP/CLI runtime written in strictly typed Python (`mypy --strict`, McCabe complexity <= 15, >= 85% branch coverage).

## Capabilities

- **Physics (`apex_runtime.physics`)**:
  - Symplectic N-body integration (Velocity Verlet & 4th-order Forest-Ruth)
  - Dormand-Prince 5(4) adaptive ODE solver (`solve_ivp_rk45`, adapted from SciPy)
  - Classical Keplerian orbital elements (`rv2coe`, `coe2rv`, elliptic Kepler solver verified against Curtis Exercise 4.3, adapted from poliastro)
  - 6-DOF quaternion rigid-body kinematics and CFL-guarded 1D FDTD wave propagation
- **Chemistry (`apex_runtime.chemistry`)**:
  - Two-range NASA-7 GRI-Mech 3.0 thermodynamic polynomials (`Cp`, `H`, `S`, `G`, `Kp`) and Brent-solved adiabatic flame temperature (adapted from Cantera)
  - Exact rational Gaussian-elimination stoichiometry over `fractions.Fraction` with ionic/redox charge balance and underdetermined system rejection (adapted from ChemPy)
  - IUPAC periodic table parser, Arrhenius kinetics, and Gibbs thermodynamics
- **Algorithms (`apex_runtime.algorithms`)**:
  - Brent's bracketed root finder (`brentq`, adapted from SciPy)
  - Numerical linear algebra (`lu_factor`, `lu_solve`, Householder `qr_least_squares`, `cholesky_decompose`)
  - Cooley-Tukey radix-2 FFT polynomial convolution, primal Simplex LP, Dinic max-flow/min-cut, Andrew's monotone-chain convex hull, and DPLL SAT
- **Memory, Systems & Hardened HTTP API (`apex_runtime.memory`, `apex_runtime.systems`, `apex_runtime.server`)**:
  - Bi-temporal SQLite WAL store with SHA-256 tamper-evident episodic chaining
  - POSIX process supervisor with exponential backoff and AST complexity/annotation gates
  - OWASP-header-hardened HTTP JSON API with `/healthz`, bounded payload sizes (`413` on oversize), allowlisted CORS, and live scientific compute endpoints

## Install

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/GlacierEQ/apex-runtime.git
cd apex-runtime
uv sync --locked
```

Copy `.env.example` to `.env` if overriding default server host, port, CORS allowlist, or database path.

## Run

```bash
uv run apex-runtime --version
uv run apex-runtime status
uv run apex-runtime bench --json
uv run apex-runtime physics elements
uv run apex-runtime physics orbit
uv run apex-runtime chem "MnO4- + Fe^2+ + H+ -> Mn^2+ + Fe^3+ + H2O"
uv run apex-runtime algo linalg
uv run apex-runtime serve --port 8088
```

### HTTP Compute Endpoints

- `GET /healthz` — liveness & SQLite SHA-256 chain verification
- `GET /api/status` — runtime capabilities
- `POST /api/chemistry/balance` — exact mass + charge stoichiometry (`{"equation": "..."}`)
- `POST /api/chemistry/flame` — NASA-7 GRI-Mech 3.0 adiabatic flame temperature & reaction thermo
- `POST /api/physics/elements` — Cartesian `(r, v)` to classical Keplerian elements
- `POST /api/algorithms/linear-solve` — LU partial-pivoting linear solver (`{"matrix": [...], "rhs": [...]}`)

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

## Provenance & License

MIT — see [LICENSE](LICENSE). Upstream permissive attributions (SciPy BSD-3-Clause, Cantera BSD-3-Clause, ChemPy BSD-2-Clause, poliastro MIT) are documented in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
