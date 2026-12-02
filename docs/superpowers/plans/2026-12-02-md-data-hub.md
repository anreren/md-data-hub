# MD Data Hub Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (inline execution selected by user) or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a portable, local-network multi-user scientific data repository and real-time molecular dynamics plotting web app (FastAPI + Polars + SQLite + React + AG Grid Community + Plotly.js) that runs seamlessly on Windows and Linux.

**Architecture:** Single-port FastAPI server storing metadata in SQLite (`data/app.db`) and binary files by opaque UUID keys (`data/storage/blobs/`), serving a pre-built React TypeScript SPA (`backend/static/`). Polars handles fast tabular parsing, pagination, statistics, and full-data replica aggregations on the backend, while AG Grid Community and Plotly.js (plus client-side `jsPDF` + `svg2pdf.js`) deliver zero-latency cosmetic editing and PNG/SVG/PDF export in the browser.

**Tech Stack:** Python 3.10+, FastAPI, Uvicorn, SQLAlchemy 2.0 (SQLite WAL), Polars, NumPy, bcrypt, PyJWT, React 18, TypeScript, Vite, Tailwind CSS, AG Grid Community, Plotly.js, jsPDF, svg2pdf.js.

**Spec:** `docs/superpowers/specs/2026-12-02-md-data-hub-design.md`

## Global Constraints

- Runs on Windows (dev/test) and Linux (deploy) with zero code modifications; binds `0.0.0.0` (default port `8000`).
- Target machine requires only Python 3.10+ (frontend pre-built into `backend/static/`); optional `Dockerfile` / `docker-compose.yml` included.
- All persistent data lives exclusively under `DATA_DIR` (default `./data`): `app.db` + `storage/blobs/`.
- Strictly open-source free packages only: AG Grid Community only (no Enterprise features).
- No native OS C libraries (no Cairo/GTK); PDF export uses browser-side SVG→PDF (`jsPDF` + `svg2pdf.js`).
- Zero backend calls on purely cosmetic chart changes; statistical transforms (Mean ± SD, rolling mean, histogram/boxplot/violin) always run on 100% raw data in Polars.
- Preview downsampling threshold: `15,000` points/series via LTTB; vector export cap: `50,000` total vertices (`100%` raw points whenever total ≤ `50,000`).
- Table editing cap: `50,000` rows; `.dat`/`.xvg` edits always save as a new copy (never corrupting raw scientific files).

## Review Focus

1. **Private Home & Workspace isolation under forged IDs:** A logged-in user requesting another user's `node_id`, `workspace_id`, or `plot_project_id` (including cross-workspace series in `/api/plots/query` or `/api/nodes/download-zip`) must receive `403`/`404` and never leak filenames or data.
2. **Duplicate filenames at workspace root (`parent_id IS NULL`) & path traversal in relative folder uploads:** SQLite treats `NULL != NULL` in UNIQUE indexes, and multipart folder uploads may send `../evil.dat` or Windows backslashes `300K\rep1\rmsd.dat`; both must be normalized/enforced safely.
3. **Malformed or exotic scientific `.dat`/`.xvg` files:** Files with irregular multi-space padding, leading spaces, UTF-8 BOM, CRLF line endings, `#Frame RMSD` header comments, `@ s0 legend "300K"`, `&` multi-block separators, or non-numeric trailing comments must parse without crashing.
4. **Unaligned replica lengths/grids in Mean ± SD:** Replicas with different frame counts or X spacing must interpolate cleanly onto their shared X overlap and set `interpolated: true` instead of raising shape errors or silently misaligning points.
5. **Saved Plot Project resilience when a referenced file is deleted or access is revoked:** Reopening a saved `PlotProject` after a referenced file is removed or unshared must still open the project cleanly and report the missing/inaccessible `node_id`s so the user can replace them without losing layout/styling.

---

## File Structure

- Root: `.gitignore`, `.env.example`, `iniciar.bat`, `iniciar.sh`, `Dockerfile`, `docker-compose.yml`, `README.md`
- Backend:
  - `backend/requirements.txt`
  - `backend/app/config.py`, `db.py`, `models.py`, `security.py`, `storage.py`, `permissions.py`, `main.py`
  - `backend/app/routers/auth.py`, `users.py`, `workspaces.py`, `files.py`, `tables.py`, `plots.py`
  - `backend/app/services/tabular.py`, `plotting.py`
  - `backend/tests/conftest.py`, `test_auth_users.py`, `test_workspaces_files.py`, `test_tabular.py`, `test_plotting.py`, `test_plot_projects_presets.py`
- Frontend:
  - `frontend/package.json`, `vite.config.ts`, `tsconfig.json`, `index.html`, `src/index.css`
  - `frontend/src/api/client.ts`, `src/types/index.ts`, `src/context/AuthContext.tsx`
  - `frontend/src/components/AppShell.tsx`, `src/components/ShareWorkspaceModal.tsx`, `src/components/FilePickerModal.tsx`
  - `frontend/src/pages/LoginPage.tsx`, `FilesPage.tsx`, `TablePage.tsx`, `PlotStudioPage.tsx`, `ProjectsPage.tsx`, `AdminUsersPage.tsx`
  - `frontend/src/components/plot/PlotCanvas.tsx`, `SeriesTab.tsx`, `LayoutTab.tsx`, `AxesTab.tsx`, `LegendAnnotationsTab.tsx`, `exportPlot.ts`, `palettes.ts`, `buildPlotlySpec.ts`

---

### Task 1: Project Scaffold, Config, Database Models, and Auth/Users API

**Files:**
- Create: `.gitignore`, `.env.example`, `backend/requirements.txt`, `backend/app/__init__.py`, `backend/app/config.py`, `backend/app/db.py`, `backend/app/models.py`, `backend/app/security.py`, `backend/app/routers/__init__.py`, `backend/app/routers/auth.py`, `backend/app/routers/users.py`, `backend/app/main.py`
- Test: `backend/tests/conftest.py`, `backend/tests/test_auth_users.py`

**Interfaces:**
- Produces: `Settings`, `get_settings()`, `Base`, `init_db()`, `get_db()`, ORM models (`User`, `Workspace`, `WorkspaceMember`, `Node`, `PlotProject`, `PlotPreset`), `get_current_user`, `require_admin`, REST endpoints `/api/auth/*` and `/api/users/*`.

- [ ] **Step 1:** Initialize git repository, create `.gitignore`, `.env.example`, `backend/requirements.txt`, and create Python virtual environment + install dependencies.
- [ ] **Step 2:** Write failing tests in `backend/tests/conftest.py` and `backend/tests/test_auth_users.py` verifying: default admin seeding + private home auto-creation, login/logout cookie `HttpOnly` flow, password change, admin user creation/deactivation/reset, non-admin `403` on admin routes, and `/api/users/directory` returning active user summaries without password hashes.
- [ ] **Step 3:** Run `pytest backend/tests/test_auth_users.py -v` and confirm failure.
- [ ] **Step 4:** Implement `config.py`, `db.py` (SQLite WAL + foreign keys), `models.py`, `security.py` (`bcrypt` + `PyJWT` `HttpOnly` cookie `mdhub_session`), `routers/auth.py`, `routers/users.py`, and base `main.py`.
- [ ] **Step 5:** Run `pytest backend/tests/test_auth_users.py -v` and confirm all pass; commit.

---

### Task 2: Workspaces, Permissions, Blob Storage, and File Manager API

**Files:**
- Create: `backend/app/storage.py`, `backend/app/permissions.py`, `backend/app/routers/workspaces.py`, `backend/app/routers/files.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_workspaces_files.py`

**Interfaces:**
- Consumes: Task 1 ORM models, `get_db`, `get_current_user`, `get_settings`.
- Produces: `save_blob`, `blob_path`, `delete_blob`, `copy_blob`, `require_workspace_role(db, user, workspace_id, min_role)`, REST endpoints `/api/workspaces/*`, `/api/workspaces/{ws_id}/nodes`, `/api/workspaces/{ws_id}/folders`, `/api/workspaces/{ws_id}/upload`, `/api/nodes/{id}/download`, `/api/nodes/download-zip`, `/api/nodes/{id}` (PATCH/DELETE), `/api/nodes/{id}/copy`.

- [ ] **Step 1:** Write failing tests in `backend/tests/test_workspaces_files.py` covering:
  - Private home isolation (even admin cannot access another user's private home via API).
  - Creating shared workspace, adding `viewer` and `editor` members, verifying `viewer` can list/download but gets `403` on upload/delete/rename, `editor` can upload/rename/delete, only `owner` (or `admin`) can modify members or delete the workspace.
  - Multi-file and nested folder upload (`relative_paths` including Windows `\` separators and `../` traversal rejection).
  - Duplicate name conflict at root (`parent_id IS NULL`) and inside folders.
  - Recursive search (`?q=rmsd`), rename, move, copy across workspaces (Home → Shared), single download, multi-node/folder `.zip` download (verifying cross-workspace unauthorized ID rejection), and recursive delete cleaning up blobs.
- [ ] **Step 2:** Run `pytest backend/tests/test_workspaces_files.py -v` and confirm failure.
- [ ] **Step 3:** Implement `storage.py`, `permissions.py`, `routers/workspaces.py`, and `routers/files.py`; mount routers in `main.py`.
- [ ] **Step 4:** Run `pytest backend/tests/test_workspaces_files.py -v` and confirm all pass; commit.

---

### Task 3: Polars Scientific Parser & Excel-Style Table API

**Files:**
- Create: `backend/app/services/__init__.py`, `backend/app/services/tabular.py`, `backend/app/routers/tables.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_tabular.py`

**Interfaces:**
- Consumes: Task 2 `blob_path`, `save_blob`, `require_workspace_role`, `Node`.
- Produces: `inspect_tabular_file(path, parse_config)` returning blocks/metadata/columns/DataFrame; REST endpoints `GET /api/nodes/{id}/table`, `GET /api/nodes/{id}/table/stats`, `PUT /api/nodes/{id}/table/config`, `POST /api/nodes/{id}/table/save-copy`, `GET /api/nodes/{id}/table/export`.

- [ ] **Step 1:** Write failing tests in `backend/tests/test_tabular.py` covering:
  - AMBER `cpptraj` whitespace-padded `.dat` with `#Frame RMSD` header comment, leading spaces, and CRLF endings.
  - GROMACS `.xvg` single-block with `@ title`, `@ xaxis label`, `@ yaxis label`, `@ s0 legend`.
  - GROMACS `.xvg` multi-block separated by `&` (block list + reading block 0 vs block 1).
  - CSV/TSV with UTF-8 BOM and headerless numeric `.dat` generating `Col 1`, `Col 2`.
  - Pagination, server-side sorting, column filtering, full-dataset summary stats (`count`, `min`, `max`, `mean`, `std`).
  - Saving custom column labels / parse config in `Node.parse_config_json` without modifying the blob.
  - `save-copy` creating a new file node (preserving original `.dat` blob untouched) and rejecting >50,000 rows or viewer-only users (`403`).
- [ ] **Step 2:** Run `pytest backend/tests/test_tabular.py -v` and confirm failure.
- [ ] **Step 3:** Implement `services/tabular.py` and `routers/tables.py`; mount in `main.py`.
- [ ] **Step 4:** Run `pytest backend/tests/test_tabular.py -v` and confirm all pass; commit.

---

### Task 4: Plot Analytics (Polars + LTTB + Mean ± SD), Saved Plot Projects & Presets API

**Files:**
- Create: `backend/app/services/plotting.py`, `backend/app/routers/plots.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_plotting.py`, `backend/tests/test_plot_projects_presets.py`

**Interfaces:**
- Consumes: Task 2 permissions, Task 3 `inspect_tabular_file`, `PlotProject`, `PlotPreset`.
- Produces: `lttb_downsample(x, y, threshold)`, `query_plot_data(db, user, payload)`, REST endpoints `POST /api/plots/query`, `/api/plots/projects/*`, `/api/plots/presets/*`.

- [ ] **Step 1:** Write failing tests in `backend/tests/test_plotting.py` and `backend/tests/test_plot_projects_presets.py` covering:
  - Multi-file batch query with X/Y unit scaling & offset (`frames -> ns`, `Å -> nm`) and `.xvg` block selection.
  - LTTB downsampling preserving first/last points and peaks on a 30,000-point series (`preview` ≤ 15,000; `export` 100% raw when total ≤ 50,000 and capped to 50,000 total vertices above that).
  - Rolling mean computed on 100% raw data in Polars before downsampling.
  - Replica grouping **Mean ± SD** on 100% raw data: exact X match (`interpolated: false`) and unaligned X grids (`interpolated: true` on shared overlap).
  - Histogram / Boxplot / Violin summary computations on 100% raw data.
  - Cross-workspace unauthorized `node_id` rejection (`403`/`404`).
  - CRUD for saved `PlotProject` (Home private + Shared workspace viewer/editor roles) and graceful missing/revoked file reporting when reopening a project after a referenced file is deleted.
  - CRUD for `PlotPreset` (private and shared).
- [ ] **Step 2:** Run `pytest backend/tests/test_plotting.py backend/tests/test_plot_projects_presets.py -v` and confirm failure.
- [ ] **Step 3:** Implement `services/plotting.py` and `routers/plots.py`; mount in `main.py`.
- [ ] **Step 4:** Run `pytest backend/tests/ -v` and confirm entire backend suite passes; commit.

---

### Task 5: React Frontend Foundation, Auth, Admin, File Manager, and AG Grid Table Viewer

**Files:**
- Create: `frontend/package.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/index.html`, `frontend/src/index.css`, `frontend/src/api/client.ts`, `frontend/src/types/index.ts`, `frontend/src/context/AuthContext.tsx`, `frontend/src/components/AppShell.tsx`, `frontend/src/components/ShareWorkspaceModal.tsx`, `frontend/src/pages/LoginPage.tsx`, `frontend/src/pages/FilesPage.tsx`, `frontend/src/pages/TablePage.tsx`, `frontend/src/pages/AdminUsersPage.tsx`, `frontend/src/App.tsx`, `frontend/src/main.tsx`
- Modify: `backend/app/main.py` (SPA static serving from `backend/static/`)

**Interfaces:**
- Consumes: All `/api/auth/*`, `/api/users/*`, `/api/workspaces/*`, `/api/nodes/*`, `/api/nodes/{id}/table*` endpoints.
- Produces: Compiled SPA bundle in `backend/static/`, reusable `FilePickerModal` and typed `api` client consumed by Task 6.

- [ ] **Step 1:** Scaffold `frontend/` with Vite + React + TypeScript + Tailwind CSS + AG Grid Community + Plotly.js + jsPDF + svg2pdf.js + Lucide icons; configure `vite.config.ts` to build directly to `../backend/static` and proxy `/api` in dev.
- [ ] **Step 2:** Implement typed API client, `AuthContext`, `LoginPage`, `AppShell` (scientific workbench palette, tabular numerals, password change modal), and `AdminUsersPage`.
- [ ] **Step 3:** Implement `FilesPage` + `ShareWorkspaceModal`: Home & Shared sidebar, create/edit shared directory members (`viewer`/`editor`), breadcrumbs, recursive search, multi-file & folder drag-and-drop upload, ZIP download, rename/move/copy/delete, multi-select "Abrir no Estúdio de Gráficos".
- [ ] **Step 4:** Implement `TablePage` using **AG Grid Community**: paginated/sorted/filtered remote data loading, `.xvg` block switcher, parse settings bar, per-column Polars stats strip, single-cell & multi-row `Ctrl+C` TSV Excel copy + "Copiar coluna" / "Copiar página", safe edit mode (≤50k rows → "Salvar como cópia"), CSV/TSV export, and "Plotar no Estúdio".
- [ ] **Step 5:** Run `npm run build` inside `frontend/` and verify zero TypeScript/Vite errors; commit.

---

### Task 6: Real-Time Plot Studio (Plotly.js), Saved Projects, Presets, and PNG/SVG/PDF Export

**Files:**
- Create: `frontend/src/components/FilePickerModal.tsx`, `frontend/src/components/plot/palettes.ts`, `frontend/src/components/plot/buildPlotlySpec.ts`, `frontend/src/components/plot/exportPlot.ts`, `frontend/src/components/plot/PlotCanvas.tsx`, `frontend/src/components/plot/SeriesTab.tsx`, `frontend/src/components/plot/LayoutTab.tsx`, `frontend/src/components/plot/AxesTab.tsx`, `frontend/src/components/plot/LegendAnnotationsTab.tsx`, `frontend/src/pages/PlotStudioPage.tsx`, `frontend/src/pages/ProjectsPage.tsx`
- Modify: `frontend/src/App.tsx`

**Interfaces:**
- Consumes: Task 4 `/api/plots/*` endpoints and Task 5 `api` client & `FilePickerModal`.
- Produces: Complete interactive Plot Studio + Projects page with zero-latency cosmetic preview and PNG (150/300/600 DPI) / SVG / vector PDF export.

- [ ] **Step 1:** Implement `palettes.ts` (Okabe-Ito, Viridis, Plasma, Tab10, Nature/Science + base themes) and pure function `buildPlotlySpec(state, queryData)` supporting overlaid curves, configurable subplot grid (`rows × cols`), synchronized vs. independent per-panel axes/chart types, Mean ± SD shaded bands, line/scatter/area/histogram/boxplot/violin, reference lines, and annotations.
- [ ] **Step 2:** Write unit tests (`vitest`) for `buildPlotlySpec` verifying overlaid vs. multi-panel layouts, synchronized vs. independent panel overrides, Mean ± SD trace generation, and theme/axis mapping; verify RED→GREEN.
- [ ] **Step 3:** Implement `exportPlot.ts` (PNG 150/300/600 DPI, SVG, and vector PDF via `jsPDF` + `svg2pdf.js` with full high-res backend fetch up to 50,000 total vertices) and `PlotCanvas.tsx`.
- [ ] **Step 4:** Implement `SeriesTab`, `LayoutTab`, `AxesTab`, `LegendAnnotationsTab`, `FilePickerModal`, `PlotStudioPage` (with quick MD templates, missing-file replacement banner, save/apply presets, save/load full projects), and `ProjectsPage`.
- [ ] **Step 5:** Run `npm test` and `npm run build` in `frontend/` and verify clean exit 0; commit.

---

### Task 7: Portability Scripts (Windows/Linux), Sample MD Data Generator, Docker, and Full Verification

**Files:**
- Create: `iniciar.bat`, `iniciar.sh`, `Dockerfile`, `docker-compose.yml`, `README.md`, `backend/scripts/seed_demo_md.py`

**Interfaces:**
- Produces: Turnkey Windows & Linux portable startup scripts, optional Docker deployment, optional demo MD `.dat` generator (3 temps × 3 replicas RMSD & RMSF), and end-to-end verified system.

- [ ] **Step 1:** Create `iniciar.bat` (Windows) and `iniciar.sh` (Linux) that bootstrap `.venv` (via `uv` or `python -m venv`), install `backend/requirements.txt`, bind `0.0.0.0:${PORT:-8000}`, and print both `http://localhost:<PORT>` and detected LAN IPv4 address.
- [ ] **Step 2:** Create `Dockerfile`, `docker-compose.yml`, `README.md`, and `backend/scripts/seed_demo_md.py` (generates realistic 300K/350K/400K × 3 replicas `rmsd.dat` and `rmsf.dat` into a demo workspace on demand for testing/demonstration).
- [ ] **Step 3:** Run full backend `pytest`, frontend `vitest` + `npm run build`, start the real FastAPI server serving `backend/static/`, and verify end-to-end (health, login, upload `.dat`, table stats/rows, plot query, project save/reopen, frontend HTML + assets served cleanly, and stop server cleanly).
- [ ] **Step 4:** Dispatch final whole-branch code review (`research` subagent), address any Critical/Important findings with TDD, re-verify full test suite + build, commit final clean state.
