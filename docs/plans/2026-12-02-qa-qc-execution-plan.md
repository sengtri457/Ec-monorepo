# Full-Spectrum Senior QA/QC Execution Plan

> **For Antigravity:** REQUIRED WORKFLOW: Use `.agent/workflows/execute-plan.md` to execute this plan in single-flow mode.

**Goal:** Execute a complete 4-Gate Senior QA/QC audit across `ec-monorepo` (static/security/build gates, automated backend & frontend suites, test gap closure, live Docker Compose integration & adversarial API testing, and live browser E2E UX/MapLibre verification) and produce a formal defect & release sign-off report without modifying production code until defects are reviewed and approved.

**Architecture:** Sequential 4-Gate SDET/QA pipeline executed on isolated branch `qa/full-system-audit`. Static analysis & migration drift checks run first, followed by baseline automated suites (`pytest` + `vitest`), targeted unit/regression test additions for uncovered shared libraries and frontend clients, live Docker Compose (`--profile all`) API & security testing through the Nginx gateway, and isolated browser subagent testing of `apps/web` (`:3000`) and `apps/admin` (`:3001`).

**Tech Stack:** Next.js 16, React 19, TypeScript 5, Vitest 5, ESLint 9, Turborepo, Django 5/6, DRF, Pytest 9, Ruff rules, PostgreSQL 16, Nginx API Gateway, Docker Compose, MapLibre GL.

---

### Task 55: Workspace Isolation, QA Plan & Live Tracker Setup

**Files:**
- Create: `docs/plans/2026-12-02-qa-qc-execution-plan.md`
- Modify: `docs/plans/task.md`

**Step 1: Verify branch isolation**
Run: `git branch --show-current` -> Expected: `qa/full-system-audit`

**Step 2: Register QA Tasks 55-61 in `docs/plans/task.md`**
Keep Tasks 1-54 untouched; append Tasks 55-61 in table-only format.

---

### Task 56: Gate 1 — Static, Build, Migration Drift & Config Security Audit

**Files:**
- Inspect: `ruff.toml`, `backend/api-gateway/nginx.conf`, `infrastructure/docker/docker-compose.yml`, `.github/workflows/*.yml`

**Step 1: Frontend TypeScript & ESLint**
Run: `pnpm typecheck` and `pnpm lint` -> Expected: exit 0 across `web`, `admin`, `map-basemap`, `types`.

**Step 2: Frontend Production Builds**
Run: `pnpm build` -> Expected: exit 0 for Next.js production builds (`apps/web`, `apps/admin`).

**Step 3: Django Migration Drift Checks**
Run: `TESTING=True python -B backend/services/<svc>/manage.py makemigrations --check --dry-run` across all 5 microservices (`user-service`, `product-service`, `order-service`, `payment-service`, `notification-service`).

**Step 4: Python Static Quality Check (Ruff Rules Equivalence)**
Check AST/compile and `ruff.toml` rules (`E9`, `F63`, `F7`, `F82`, `F401`, `F841`, `E722`, `E402`) across active microservices, `packages/py-common`, and `scripts/`, plus inspect `nginx.conf` & `docker-compose.yml` for security/config drift.

---

### Task 57: Gate 2A — Baseline Automated Test Execution

**Step 1: Run Frontend Vitest Suite**
Run: `pnpm test` -> Record exact per-workspace file & test counts.

**Step 2: Run Microservices Pytest Suite**
Run: `python scripts/run_all_tests.py` -> Record exact per-service pass/fail counts across all 5 services.

**Step 3: Run Legacy Monolith Reference Suite**
Run: `python -m pytest -v` inside `backend/ecommerce-django-backend` -> Record exact pass/fail counts (matching `.github/workflows/backend-tests.yml`).

---

### Task 58: Gate 2B — Coverage Gap Audit & Missing Automated Regression Tests

**Scope & Constraints:**
- Audit `packages/py-common` (currently 0 unit tests), `apps/web/lib/*`, `apps/admin/lib/*`, and negative/edge cases in microservices.
- Write ONLY test files (`packages/py-common/tests/test_py_common.py`, and targeted Vitest files under `apps/web/__tests__/` and `apps/admin/__tests__/`). Do NOT modify production code; any bugs uncovered during test writing are logged as defect tickets in the QA report!
- Follow TDD & two-stage review (spec compliance + code quality) for each test file added.

---

### Task 59: Gate 3 — Live Docker Compose Integration & Adversarial API QA

**Step 1: Start Docker Desktop & Full Compose Stack**
Launch Docker Desktop if stopped, wait for engine readiness, then run:
`docker compose -f infrastructure/docker/docker-compose.yml --profile all up --build -d`
Verify all 8 containers (`postgres`, `user-service`, `product-service`, `order-service`, `payment-service`, `notification-service`, `gateway`, `web`, `admin`) reach `healthy`.

**Step 2: Verify Seeded Data & Existing E2E Pipeline Scripts**
Check catalog/admin seed state; seed if DB is fresh. Run:
- `python test_live_gateway.py`
- `python scripts/verify_admin_pipeline.py`

**Step 3: Adversarial & Security API QA Matrix**
Execute scripted HTTP probes (read/write API calls only against `http://localhost/api/v1`) covering:
1. Nginx gateway blocks `/internal/*` and strips spoofable `X-Skip-Stock-Reservation`.
2. Inactive account blocked on login/refresh; non-staff blocked on `/auth/admin/login/` and `/orders/admin/*`.
3. Guest order & payment authorization boundaries (`X-Order-Token`, `X-Rider-Token`, missing/invalid token -> 403/401, `PaymentOrderByUUIDView` returns 403 before 404).
4. Cancelled order payment creation blocked (`400`); overselling / invalid quantity rejected; tampered KHQR amount rejected.

---

### Task 60: Gate 4 — Live Browser E2E, MapLibre & UX Audit

**Step 1: Consumer Storefront (`http://localhost:3000`) via `browser` subagent**
Test: Home page, Catalog & filters, Product Detail & Variant selection, Add to Cart, Checkout (KHQR + COD), Invoice, Order Tracking (`/tracking` & MapLibre map), Rider GPS route (`/rider/...`), Login/Profile/Wishlist, responsive viewport & console/network errors.

**Step 2: Admin & Fleet Dispatch Portal (`http://localhost:3001`) via `browser` subagent**
Test: Admin login & RBAC redirect, Dashboard KPIs, Orders queue & order detail lifecycle transitions + rider link, Fleet Dispatch MapLibre dark vector map, Inventory & Movements ledger, Product Catalog create/edit/delete, console/network errors.

---

### Task 61: Senior QA/QC Sign-Off Report & Clean Verification

**Files:**
- Create: `docs/plans/2026-12-02-qa-qc-report.md`
- Modify: `docs/plans/task.md`

**Step 1: Re-run Full Automated Verification**
Ensure all newly added tests + baseline tests pass cleanly after final test edit.

**Step 2: Write Formal Senior QA/QC Report**
Document:
- Executive Release Recommendation (GO / CONDITIONAL GO / NO-GO)
- Gate 1–4 Execution Matrix with exact observed command outputs & counts
- New Automated Regression Tests Added
- Prioritized Defect Register (`P0` Critical, `P1` High, `P2` Medium, `P3` Low) with exact reproduction steps, observed vs. expected behavior, and file/line root causes
- Open Risks & Recommended Next Steps for Engineering Approval.
