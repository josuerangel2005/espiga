# Feature: panaderia-mvp
Objective: build the MVP described in `PROYECTO_PANADERIA.md` (Flask + SQLAlchemy + Jinja2, OOP, layered MVC). Code is written by Codex/OpenCode; the parent (Claude) plans, delegates and verifies.
Branch: `feat/mvp` · Delivery: `ask-on-risk` · Test runner: `.venv/bin/pytest -q`

## Specs

- **S1 — Source of truth.** All functional requirements are `PROYECTO_PANADERIA.md` RF-01..RF-18 (RF-19 CSV export included as an extra), sections 3, 6, 7, 9, 10, 11 (MVP) and 12. Workers MUST read that file. Where this document and that file differ, this document wins (it records later decisions).
- **S2 — Decided stack (resolves section 14).** Flask (app factory + blueprints), Flask-SQLAlchemy, Flask-Login, `werkzeug.security` for hashing, Flask-WTF for CSRF, Jinja2 templates, Tailwind via CDN (until the v0 UI is adapted), vanilla JS with `fetch` for the cart, Chart.js for admin charts. Database: SQLite in dev via `SQLALCHEMY_DATABASE_URI` env var (portable to PostgreSQL). Python 3.14 in `.venv`.
- **S3 — Payment.** No payment gateway. Payment is cash on delivery / in store. Orders start in state `PENDIENTE`.
- **S4 — Delivery.** User decision: "Yes, both (Recommended)" → `tipo_entrega = RECOGIDA | DOMICILIO`; `direccion_entrega` required only for `DOMICILIO`. No delivery fees, couriers or routes. Pre-fill the address from `Cliente.direccion` when logged in.
- **S5 — OOP design.** Classes from section 6 of the source doc: `Usuario` abstract (ABC semantics; abstract method(s) overridden by `Cliente` and `Administrador`, SQLAlchemy single-table polymorphic inheritance on `rol`), encapsulated `_password_hash` with methods, `Carrito`/`ItemCarrito` as plain domain objects (serialized to the Flask session, not a DB table), `Pedido.cambiar_estado()` enforcing the allowed transitions `PENDIENTE → EN_PREPARACION → LISTO → ENTREGADO / CANCELADO` (cancel allowed from any non-final state), `DetallePedido` stores `precio_unitario` at confirmation, `GeneradorReportes` and `ServicioWhatsApp` as services. Business logic lives in models/services, never in routes.
- **S6 — Order rules.** Web checkout requires login. WhatsApp order does not: visitor supplies `nombre_contacto` + `telefono_contacto` (validated); logged-in client data comes from profile. Every order (WEB or WHATSAPP) is persisted BEFORE opening WhatsApp; the message includes the order number, items, quantities, total, delivery type/address, URL-encoded with `urllib.parse.quote`, link `https://wa.me/<numero>?text=<mensaje>`. Bakery number from config `WHATSAPP_NUMERO`. Prices are always taken from the DB, never from the client. Inactive or out-of-stock products cannot be ordered.
- **S7 — Security.** Role-based access (admin routes return 403/redirect for non-admins), CSRF on all forms and JSON POSTs, Jinja autoescape (no `|safe` on user data), ORM-only queries, input validation, `SECRET_KEY` from env.
- **S8 — UI contract.** Templates are provisional until the v0 design arrives. Each route documents its template name and context variables in `docs/ui-contract.md` so the v0 adaptation (T5) only replaces markup. Responsive, mobile-first.
- **S9 — Tooling.** `requirements.txt`, `config.py`, `run.py`, `seed.py` (categories, ~12 sample products, one admin `admin@panaderia.local` with password from env `ADMIN_PASSWORD` default `admin123` only in dev), `README.md` with setup/run/test instructions. Tests with pytest + an in-memory SQLite fixture; tests go through the public interface (Flask test client for routes).
- **S10 — Brand.** Provisional brand (placeholder name "Panadería La Espiga", warm palette: crust brown, cream, wheat gold) via a single place (Tailwind config/CSS variables) so it is easy to change.

- **S11 — v0 UI adaptation.** Source: user's v0 export (`~/Descargas/project.zip`, staged read-only at `.v0/`, gitignored). Port its look to the existing Jinja2 templates WITHOUT changing routes, endpoint names, form field names, JSON APIs or context variables (contracts: `docs/ui-contract.md`, `docs/ui-contract-admin.md`). Tailwind v4 compiled locally: source `app/static/css/input.css` (v0 `@theme` tokens from `.v0/app/globals.css`), output `app/static/css/app.css` committed, built with `npm run build:css`; remove the Tailwind CDN. React interactivity rebuilt in small vanilla JS; lucide icons as inline SVG via Jinja macros; reusable pieces as Jinja macros (atomic: components → page templates). Images from `.v0/public/images` copied into `app/static/img/`. Mock data in v0 is NOT ported; data comes from the views.

- **S12 — UI gaps (user: "Si por favor ataque esas falencias").** (a) cart thumbnails: cart JSON/snapshot gains an optional `imagen` field (additive; existing fields unchanged); (b) catalog sort `?orden=precio_asc|precio_desc|nombre` combinable with `categoria` and `q`; (c) footer data configurable via env (`PANADERIA_DIRECCION`, `PANADERIA_HORARIO`, `PANADERIA_INSTAGRAM`, `PANADERIA_FACEBOOK`), each rendered only when set, never invented; (d) product form `activo` checkbox (create + edit); (e) popular ranking shows revenue per product (sum cantidad*precio_unitario, excluding CANCELADO), also in CSV.

## Tasks

| ID | Specs | Scope | Route | Status | Commit |
|---|---|---|---|---|---|
| T1 | S1,S2,S5,S7,S9,S10 | Foundation: app factory, config, all models, services (reportes, whatsapp), Carrito domain, seed, base template, blueprint stubs registered, unit tests | delegated: codex (foundation everything else depends on) | done (13 tests green, parent re-ran) | 50484b8 |
| T2 | S1,S6,S7,S8 | Auth (RF-05..08) + public catalog (RF-01..04) + cart/checkout/WhatsApp (RF-09..13) + client history | delegated: codex (after T1) | done (21 tests green, parent re-ran) | 4b0c189 |
| T3 | S1,S3,S5,S7,S8 | Admin panel (RF-14..19): CRUD products/categories, orders + state changes + method filter, dashboard Chart.js, popular ranking, clients, CSV | delegated: opencode, parallel with T2 (disjoint surface: `app/routes/admin.py`, `app/templates/admin/`, `app/static/js/admin*`, `tests/test_admin*.py`) | done (full suite 55 passed, parent re-ran) | 6020494 |
| T4a | S8,S11 | Storefront + shared layout/theme/macros/icons/CSS build from v0 | delegated: codex (parallel with T4b; owns shared files) | done (79 passed) | 53e73f4 |
| T4b | S8,S11 | Admin templates from v0 (`app/templates/admin/**`, `admin.js`) | delegated: opencode (parallel) | done (seam: CSS rebuilt, full suite 87 passed) | de25579 |
| T6a | S12a-c | Storefront gaps | delegated: codex (parallel) | done | 867e923 |
| T6b | S12d-e | Admin gaps | delegated: opencode (parallel) | done | see L14 |
| T5 | all | Independent verification of security (S7) + final README/docs | verifier: codex read-only + 1 codex correction batch | done (recheck: all 6 items RESOLVED; full suite 72 passed, parent run) | 6f616d2 |

Route evidence: user instruction (L1) forbids the parent writing code, so every code unit is delegated; T2/T3 run in parallel because they are independent behaviors with disjoint edit surfaces.

## Log

- **L1 (2026-11-26, user, verbatim):** "Analice la documentaciónd de este proyecto, la idea es completarlo, el flujo de trabajo será que usted piensa y use codex u opencode (o los dos en paralelo) para la implementación, usted no escribe código, además para la interfaz quiero que me de el prompt y yo con v0 la genero y le paso el zip para que usted mediante el anterior fluje la adapte"
- **L2 (2026-11-26, user decisions):** Frontend "Jinja2 + v0 adapted (Recommended)"; Backend "Flask (Recommended)"; Payment "Cash on delivery / in store (Recommended)"; Delivery "Yes, both (Recommended)"; brand: provisional placeholder.
- **L3:** Repo had only the scope doc. `git init`, base commit `70c5937`, branch `feat/mvp`. `.venv` with deps installed by parent (Codex sandbox has no network).
- **L4:** T1 done by Codex, parent re-ran `pytest -q` → 13 passed; spot-checked `ServicioPedidos` (atomic stock decrement with `UPDATE ... RETURNING`, rollback). Risk: item 2 (password/CSRF) and item 4 (concurrent stock) → covered by T5 verifier. `.atl/` (tooling) gitignored.
- **L5:** T2 (codex) and T3 (opencode) launched in parallel. `config.py` owned by T2 only (adds WHATSAPP_NUMERO, UPLOAD_FOLDER, MAX_CONTENT_LENGTH); T3 writes `docs/ui-contract-admin.md`.
- **L6:** T2 done by Codex; parent re-ran T2+T1 suites → 21 passed (11 warnings: WTForms deprecation, SQLAlchemy autoflush). Risk: item 2 (auth, CSRF, order access) → T5 verifier. Browser checks pending.
- **L7:** T3 done by OpenCode; full suite 55 passed (parent re-ran). Deviations: CSV row query in route; invalid filters ignored; LOW_STOCK_THRESHOLD=5 (confirmed by user, L12); implementation preceded first RED (worker admitted). T5 security verifier launched (codex -s read-only) over 70c5937..HEAD.
- **L8:** T5 verifier (codex read-only): BLOCKERS B1 upload not decoded as image (S7 FAIL), B2 README missing (S9 FAIL). Non-blocking: dev SECRET_KEY random per process + prod cookies not Secure, CSV formula escape misses whitespace/control prefixes, no real concurrency test, cart limits in route (S5). Access control (19 admin routes 403/302), CSRF (400 without token), price tampering, guest confirmation ownership all PASSED. Parent installed pillow==13.0.0 (risk item 5, dependency). One correction batch launched (codex); then one recheck limited to these items.
- **L9:** Correction batch 6f616d2 (codex). Limited recheck: B1,B2,N1-N4 RESOLVED. Verifier sandbox could not run tmp-dir tests (8 setup errors there); parent's writable run: 72 passed. Backend MVP complete. Next: T4 waits on user's v0 zip. Open question to user: LOW_STOCK_THRESHOLD=5.
- **L10 (2026-11-26, user):** "ya esta en ~/Descargas el zip con la interfaz". Zip = Next 16 + Tailwind v4 + shadcn/base-ui, ~2k lines TSX. Decision (parent, technical): compile Tailwind v4 locally (package.json devDeps @tailwindcss/cli 4.3.5, installed by parent), commit built CSS so runtime stays Python-only. Split T4 into T4a/T4b with disjoint surfaces.
- **L11:** T4a 53e73f4, T4b de25579; seam check: CSS rebuilt + 87 passed; smoke render of all public pages 200. Parent found BUG via smoke login: seeded `admin@panaderia.local` rejected by email_validator (reserved TLD) → admin could not log in. Fixed (codex): ADMIN_EMAIL env, default admin@example.com, regression tests/test_seed.py (RED 400 → GREEN). Suite 89 passed. Pending: visual browser check by user; open UI items: cart thumbnails, price sort, footer real data, product form lacks `activo` checkbox, ranking revenue column, LOW_STOCK_THRESHOLD=5.
- **L12 (2026-11-26, user, verbatim):** "si 5" → LOW_STOCK_THRESHOLD=5 confirmed; no code change.
- **L13 (2026-11-26, user, verbatim):** "Si por favor ataque esas falencias" → S12, T6a/T6b launched in parallel.
- **L14:** T6a 867e923 (codex, RED 7 failures→GREEN), T6b (opencode, RED 15 failures→GREEN; ProductoVendido NamedTuple keeps callers; DefaultCheckedBooleanField). Seam: CSS rebuilt, full suite 104 passed. Pending: user browser check.

---

## Migración a escritorio (2026-12-07)

La totalidad de la interfaz web fue reemplazada por una aplicación de escritorio en Python + Tkinter. Se eliminaron rutas, formularios, plantillas, JS/CSS, Flask y dependencias Node.

- **Dominio y lógica de negocio:** portados a SQLAlchemy 2 plano (`app/domain`, `app/services`), conservando POO y añadiendo funciones puras para validación, formato y DTOs inmutables.
- **Interfaz:** `app/ui` (shell, tema, widgets, gráficas en `tk.Canvas`, pantallas de cliente y administrador).
- **Persistencia:** SQLite local creado por `seed.py`; sin servidor web.
- **Pruebas:** reescritas contra dominio y servicios (62 pruebas verdes).
- **Documentación:** `README.md`, `PROYECTO_PANADERIA.md` y `.env.example` actualizados; los contratos de UI web fueron eliminados.
