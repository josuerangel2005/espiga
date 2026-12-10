# Feature: demo-seed
Objective: a demo seed with real product photos that fills every screen of the Espiga desktop POS, especially the dashboard (`ServicioPanel.resumen`). Implementation by `opencode run` only; the parent (Claude) plans, launches, verifies and commits.
Branch: `feat/demo-seed` (stacked on `feat/pos-features`, PR #2) · Delivery: `ask-on-risk` · Test runner: `.venv/bin/pytest -q`

## Specs

Common rules: follow `PROYECTO_PANADERIA.md` and the existing layering. Reuse the domain models (`Usuario`, `Categoria`, `Producto`, `Venta`, `DetalleVenta`, `MovimientoInventario`, `CierreCaja`) and their invariants. Datetimes are stored as naive UTC (`utcnow_naive`); "today" and business hours are local time. Money uses `Decimal`. Generated artifacts (code, comments, docs for devs) in English; user-facing copy and README in Spanish, matching the existing README.

- **S1 — Real product photos.** User request (verbatim): "crear un seed con imágenes reales para alimentar todo y en especial el dashboard".
  - Every seeded product (base and demo) gets its OWN real photograph (no shared/generic image, no illustrations or AI images) at `assets/img/productos/<slug>.webp`, referenced as `img/productos/<slug>.webp`.
  - Source: Wikimedia Commons only, files with a free license (CC0, Public Domain, CC BY, CC BY-SA). Download once during implementation with a generic User-Agent (`EspigaSeed/1.0`); the seed itself never touches the network.
  - Processing with Pillow: center-crop to square, resize to 800×800, save as WebP quality ≈ 80, metadata stripped, each file ≤ 200 KB.
  - `assets/img/productos/CREDITS.md`: one row per photo — file, original title, author, license, source URL.
  - Existing files (`baguette.webp`, `cafe.webp`, `croissant.webp`, `galleta.webp`, `masa.webp`, `pastel.webp`, `placeholder.svg`) are not deleted. They may be reused for a product only if their origin is credited in `CREDITS.md`; otherwise use new files.
- **S2 — Base seed unchanged in shape.** `seed(config, database)` / `python seed.py` keeps creating exactly 1 user, 4 categories, 12 products and 12 `ENTRADA` movements, idempotently (existing `tests/test_config_seed.py` must pass unchanged). Only change: each base product points to its own S1 photo. The seed never modifies existing records.
- **S3 — Demo mode.** `seed(config, database, demo=True, now=None)` and `python seed.py --demo`. Demo implies the base seed first. `now` (aware or naive local datetime) is injectable for tests; default = current time.
  - Catalog: +2 products per category (20 products total), each with its S1 photo and a realistic price in COP like the base ones.
  - Users: a second admin "María López" `maria@example.com`, password from `ADMIN_PASSWORD` or the dev default under the same rule as the base admin.
  - Sales history: the 90 days ending at `now`, deterministic (`random.Random(2026)`), 15–40 sales per day with more on Saturday/Sunday, times between 07:00 and 20:00 local (today's sales only up to `now`, at least 5 sales today when `now` is after 08:00), 1–4 lines per sale, weighted product popularity (clear top 5), sellers split between both admins. `monto_recibido` ≥ total rounded up to realistic bills, `cambio` = recibido − total, total = Σ lines.
  - About 3 % of sales `ANULADA` with `fecha_anulacion`, `motivo_anulacion` and their `ANULACION` movements.
  - Inventory: daily `ENTRADA` movements ("Producción" / "Compra") before sales so stock never goes negative; each sale/annulment writes its `VENTA`/`ANULACION` movement. The `stock_resultante` chain per product must end at `Producto.stock`. Final state: at least 3 active products with stock < 5 (one at 0) so the low-stock panel is populated.
  - Cash closings: one `CierreCaja` per past day at ~20:30 local, consistent with `ServicioCaja` semantics (window = since previous closing; `ventas_efectivo` = Σ `COMPLETADA` in window; `fondo_inicial` 50 000; `efectivo_contado` with occasional small differences, positive and negative). No closing for today, so the open window shows today's sales.
  - Idempotent: if any `Venta` already exists, demo history is skipped with a printed message; running `--demo` twice creates nothing new. Fast: < 10 s on in-memory SQLite.
- **S4 — Tests.** New `tests/test_seed_demo.py` through the public interface (`seed(...)` + services): image files of every product exist on disk; `ServicioPanel.resumen()` has `ventas_dia`, `ventas_semana`, `ventas_mes` > 0, 5 `top_productos`, ≥ 3 `bajo_stock`, 5 `ultimas_ventas`; stock chain consistent for every product; totals/cambio invariants; annulled sales excluded from totals; `ServicioCaja.historial()` non-empty and `previsualizar()` counts only today's window; idempotency (two runs → same counts); base seed counts unchanged when `demo` is False.
- **S5 — Docs.** README: how to run `python seed.py --demo` (recommend a fresh DB or a backup first) and a pointer to `assets/img/productos/CREDITS.md`.

## Tasks

| ID | Specs | Edit surface | Route | Status | Commit |
|----|-------|--------------|-------|--------|--------|
| T1 | S1-S5 | `seed.py`, `assets/img/productos/*.webp` (new), `assets/img/productos/CREDITS.md` (new), `tests/test_seed_demo.py` (new), `README.md` | delegated: opencode (user rule L2) | done (RED→GREEN 9 new tests; suite 83 passed; 1 correction batch: 4 photos replaced after visual review) | this commit |

Route evidence: user rule — every implementation goes to opencode. One unit of behavior, single writer.
Risk: none expected (new data only, no existing-record mutation, tests cover it).

## Log

- **L1 (2026-12-10, user, verbatim):** "Por favor puede crear un seed con imágenes reales para alimentar todo y en especial el dashboard"
- **L2 (2026-12-10, user, verbatim):** "USTED SOLO ORQUESTA Y PIENSA (CREA LA SPEC), la implementación deléguela a opencode"
- **L3:** Decisions (parent): demo data behind `--demo` so the base seed contract and its tests stay intact; photos vendored from Wikimedia Commons with credits instead of downloading at seed time (offline, reproducible, licensed); only `EFECTIVO` exists in `MetodoPago`, so no other payment methods are faked.
- **L4:** First opencode run stopped (sandbox denied `/tmp`); relaunched with git-excluded scratch `.scratch/demo-seed/`. Result: 20 credited photos, `--demo` creates 20 products, ~2000 sales, 89 closings; second run skips. Suite 83 passed (`PYTHONPATH=.` required; pre-existing).
- **L5:** Parent visual review rejected 4 photos (jugo-naranja, chocolate-caliente, alfajor, galleta-avena); one correction batch replaced them; recheck PASS. Known deviation accepted: the 3 low-stock products end at 0. Observation (not fixed, out of scope): dashboard "ventas del día" appears to use a UTC day boundary in `GeneradorReportes`.
