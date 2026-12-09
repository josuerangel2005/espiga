# Feature: pos-features
Objective: add cash closing, stock entries, sales filters and database backup/restore to the Espiga desktop POS. Implementation by `opencode run` instances only; the parent (Claude) plans, launches, verifies and commits.
Branch: `feat/pos-features` (stacked on `feat/desktop-pos`, PR #1) · Delivery: `ask-on-risk` · Test runner: `.venv/bin/pytest -q`

## Specs

Common rules for every spec: follow `PROYECTO_PANADERIA.md` (architecture, business rules, out of scope) and the existing layering — domain rules in `app/domain`, use cases in `app/services` (constructor takes a `Session`, return immutable DTOs, raise `DomainError` with a Spanish user message), UI in `app/ui` consumes services through `app.db.session()` and never queries the ORM directly. UI copy in Spanish, matching existing screens. Datetimes are stored as naive UTC (`utcnow_naive`); user-facing dates are local. Tests: pytest against services/domain with the fixtures in `tests/conftest.py`.

- **S1 — Cierre de caja.** User choice (verbatim option): "Cierre de caja — Arqueo diario: efectivo esperado vs. contado, diferencia y registro del cierre."
  - Assumption A1: a closing covers every sale since the previous closing (or since the first sale if none), not a calendar day; it does not block new sales.
  - Assumption A2: a closing stores: user, opening timestamp (previous closing's timestamp or NULL), closing timestamp, opening float (`fondo_inicial`, ≥ 0, entered at closing), cash sales total (sum of `COMPLETADA` sales in the window; `ANULADA` excluded), number of sales, expected cash = fondo_inicial + cash sales, counted cash (≥ 0, entered), difference = counted − expected (may be negative), optional notes.
  - Money uses `Decimal`; inputs validated with the existing validators. A preview (expected amount before entering the count) is available without persisting.
  - UI: a "Cierre de caja" screen reachable from navigation, with the preview, the form, and the history of closings (newest first) showing difference highlighted when ≠ 0.
- **S2 — Entrada de mercancía.** User choice (verbatim option): "Entrada de mercancía — Registrar reposición/producción como movimiento ENTRADA, separado de los ajustes."
  - Records an `ENTRADA` `MovimientoInventario` with positive quantity (integer > 0), resulting stock and optional reason (e.g. "Producción", "Compra"), and increases product stock atomically. Inactive products allowed (assumption A3). Existing `AJUSTE` behavior unchanged.
  - UI: an action on the Inventario screen opening a dialog (product, quantity, reason).
- **S3 — Filtros de ventas.** User choice (verbatim option): "Filtros de ventas — Filtrar la lista de ventas por rango de fechas y buscar, además del estado."
  - `ServicioVentas.listar` gains optional keyword filters `desde`/`hasta` (local dates, inclusive whole days) and `texto` (matches sale id or seller name, case-insensitive), combinable with `estado` and `limit`. Existing calls keep working unchanged. `desde > hasta` raises `DomainError`.
  - UI: Ventas screen gets date-range inputs and a search box next to the state filter, plus a clear-filters action.
- **S4 — Respaldo de BD.** User choice (verbatim option): "Respaldo de BD — Crear y restaurar copias de seguridad de panaderia.db desde la app."
  - Create: consistent copy of the live SQLite database (SQLite online backup API, not a raw file copy) to a user-chosen path; default folder `respaldos/` at the project root (gitignored), default name `panaderia-YYYYMMDD-HHMMSS.db`.
  - Restore: validate the chosen file is a SQLite database that passes `PRAGMA integrity_check` and contains the app's tables; otherwise raise `DomainError` and change nothing. Before restoring, automatically back up the current database into `respaldos/`. Restore into the live database via the backup API, then dispose the engine pool; the UI asks for confirmation and logs the user out afterwards.
  - Only for file-based SQLite URLs; in-memory or non-SQLite URLs raise `DomainError`.
  - UI: actions in the admin panel ("Crear respaldo", "Restaurar respaldo") with file dialogs and confirmation.
  - Risk: item 1 (overwrites stored data) → independent verification after implementation.

## Tasks

| ID | Specs | Scope / edit surface | Route | Status | Commit |
|---|---|---|---|---|---|
| T1 | S2 | `app/services/inventario.py`, `app/ui/screens/inventario.py`, `tests/test_entrada_mercancia.py` | delegated: opencode (parallel, user rule L2) | done (RED 7 failed → GREEN 8 passed) | d3a6925 |
| T2 | S3 | `app/services/ventas.py`, `app/ui/screens/ventas.py`, `tests/test_ventas_filtros.py` | delegated: opencode (parallel) | done (RED 9 failed → GREEN 9 passed) | 752f5eb |
| T3 | S1 | `app/domain/caja.py` (new), `app/domain/__init__.py`, `app/services/caja.py` (new), `app/services/dto.py`, `app/services/__init__.py`, `app/ui/screens/caja_cierre.py` (new), `app/ui/app.py`, `tests/test_cierre_caja.py` | delegated: opencode (parallel; owns shared exports and navigation) | done (RED import error → GREEN 10 passed) | 7f56253 |
| T4 | S4 | `app/services/respaldo.py` (new), `app/ui/screens/admin_panel.py`, `config.py`, `.gitignore`, `tests/test_respaldo.py` | delegated: opencode (parallel) + independent verifier (risk item 1) | done (RED import error → GREEN 10; verifier FAIL B1-B3 → 1 correction batch, RED 5 → GREEN 15; recheck PASS) | aa4ef9f |

Route evidence: user rule (L2) — every implementation goes to opencode. Four independent behaviors with disjoint edit surfaces → launched together; shared exports (`app/services/__init__.py`, `dto.py`) and navigation (`app/ui/app.py`) owned by T3 only; T1/T2/T4 import from their own modules.

## Log

- **L1 (2026-12-08, user, verbatim):** "Si faltan features o mejorar las existentes" → parent audited RF-01..RF-29 (all implemented) and proposed gaps; user selected "Cierre de caja, Entrada de mercancía, Filtros de ventas, Respaldo de BD".
- **L2 (2026-12-08, user, verbatim):** "Bien su rol será de orquestador, solo pensará y lanzará instancias de opencode para la implementación"
- **L3:** Branch `feat/pos-features` created from `feat/desktop-pos` (7da404e). Baseline: 32 passed. Assumptions A1-A3 chosen by parent as defaults; confirmed by the user in L8.
- **L4:** T1-T4 launched in parallel (`opencode run`, default model), handoffs reference this document by task/spec.
- **L5:** All four opencode runs finished. Parent checks: every diff inside its declared surface; full suite 69 passed (`.venv/bin/python -m pytest -q`); all UI screens import. Note: bare `.venv/bin/pytest` cannot import `app` (no pytest path config) — use `python -m pytest`. Accepted notes: T1 entry is read-modify-write like existing `ajustar` (single-user desktop, no real race); T3 window does not filter by payment method (only EFECTIVO exists) and a sale voided after its closing is not deducted in the next window. T1-T3 committed; T4 held for the independent verifier (risk item 1).
- **L6:** Independent verifier (T4, read-only): S4 FAIL — B1 restore onto live file hangs, B2 create onto live file hangs, B3 relative path raises ValueError (escapes UI). Non-blocking: N1 same-second safety backup overwrite loses original data, N2 open write transaction hangs restore, N3 only table names validated (pre-`cierres_caja` backups rejected, consistent with spec), N4/N5 cosmetic. One correction batch (opencode) launched for B1-B3 + N1-N2 with verifier probes as regression tests; recheck limited to those items.
- **L7:** First correction launch made no changes (opencode auto-rejects reads outside the repo); relaunched with probes inlined in the prompt. Correction: RED 5 failed (3 timeouts) → GREEN; `tests/test_respaldo.py` 15 passed; full suite 74 passed. Parent recheck limited to B1-B3, N1, N2: all resolved (same-file guard via resolve/samefile, resolved paths, unique safety names, sqlite timeout + `sqlite3.Error` → `DomainError`). T4 committed aa4ef9f. Open for the user: confirm assumptions A1-A3; N3 (backups from before `cierres_caja` are rejected); push/PR decision. Feature complete.
- **L8 (2026-12-08, user, verbatim):** "si" → assumptions A1-A3 confirmed; branch pushed and chained PR #2 opened against `feat/desktop-pos` (PR #1): https://github.com/josuerangel2005/espiga/pull/2
