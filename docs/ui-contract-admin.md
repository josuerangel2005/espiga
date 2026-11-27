# UI contract — Admin panel (T4b)

Administration panel markup, adapted from the v0 design. `admin/base_admin.html` is a
standalone document (it does not extend the storefront `base.html`) with its own sidebar shell,
`<meta name="csrf-token">`, `static/css/app.css`, `static/js/main.js` and `static/js/admin.js`.
Endpoint names, template names, context keys, form field names, and the CSRF meta tag are the
contract this adaptation preserves.

All routes live in the `admin` blueprint with `url_prefix="/admin"` and are protected by the
`admin_required` decorator in `app/security.py`:

- Anonymous request → redirect to `auth.login` (`/login`) with `?next=<path>`.
- Logged-in non-admin → HTTP 403.

## CSRF

`admin/base_admin.html` exposes `<meta name="csrf-token" content="...">`. Every HTML form
includes the Flask-WTF CSRF field (`{{ form.hidden_tag() }}` or a hidden `csrf_token` input).
JSON POSTs from `app/static/js/admin.js` send the token in the `X-CSRFToken` header (helper
`window.adminPostJSON`). No user-supplied value is rendered with `|safe`; `|safe` is only used
inside the shared `icon()` macro for static SVG.

## Shared macros

The admin templates reuse the shared presentational macros instead of duplicating markup:

- `components/_ui.html`: `button`, `estado_badge`, `metodo_badge`, `field_errors`,
  `flash_messages`, `confirm_modal`.
- `components/_icons.html`: `icon(name, class)` for inline lucide SVGs.
- `admin/_macros.html`: admin-only helpers `brand`, `nav_link`, `money`, `producto_thumb`.

## Templates

### `admin/base_admin.html`

Standalone admin shell. Renders a two-column layout on `md+`
(`md:grid md:grid-cols-[230px_1fr]`) with a sidebar (`bg-flour`, brand, section nav) and the
content area. On mobile the sidebar collapses: a `md:hidden` button with `data-toggle="admin-nav"`
controls the `#admin-nav` wrapper through `main.js` (toggles `hidden` and `aria-expanded`).
Active section is derived from `request.endpoint` and marked with `aria-current="page"`. Blocks:
`title`, `admin` (content), `scripts` (extra scripts, used by the dashboard for Chart.js).
Defines no view context; navigation uses `admin.dashboard`, `admin.pedidos`,
`admin.productos`, `admin.categorias`, `admin.clientes` and a link back to `catalogo.index`.

### `admin/dashboard.html` — `admin.dashboard` (`GET /admin`)

Context:

- `periodo`: selected period, one of `dia`, `semana`, `mes` (invalid values fall back to `dia`).
- `periodos`: tuple `("dia", "semana", "mes")`.
- `resumen`: dict from `GeneradorReportes`:
  - `ventas_periodo`, `ventas_dia`, `ventas_semana`, `ventas_mes`, `total_vendido` (`Decimal`).
  - `numero_pedidos` (int).
  - `comparacion`: `{"WEB": int, "WHATSAPP": int}`.
  - `top_productos`: list of `ProductoVendido(nombre, unidades, ingresos)` named tuples, max 5.
    `ingresos` is the per-product revenue (`sum(cantidad * precio_unitario)`), excluding
    cancelled orders.

The period selector is rendered as three links to `?periodo=dia|semana|mes` (the current one is
marked with `aria-current`), plus an "Exportar CSV" button linking to `admin.exportar_csv` with
the current period. Chart.js loads from CDN in the `scripts` block and `static/js/admin.js`
reads `#admin-dashboard[data-periodo]`. Chart canvases: `#chart-metodos` (doughnut, theme colors
`#7a4a24` and `#d9a441`) and `#chart-productos` (bar, `#d9a441` with `#7a4a24` border). KPI cards
cover the period, day, week, month, total and order count; the product ranking renders
`<unidades> unidades` and the `Ingresos` column per row, the latter formatted with the shared
`money()` macro.

### `admin/pedidos.html` — `admin.pedidos` (`GET /admin/pedidos`)

Context:

- `pedidos`: list of `Pedido`, newest first.
- `metodo_filtro`, `estado_filtro`: sanitized filter values, or `""`.
- `metodos`: list of `MetodoPedido`; `estados`: list of `EstadoPedido`.

Filters are GET query parameters `?metodo=WEB|WHATSAPP` and `?estado=<EstadoPedido value>`.
Unknown values are ignored. Each row links to `admin.pedido_detalle` and renders a state form
(`form[data-json-estado]`) with hidden `csrf_token` and `select[name="estado"]`; it posts to
`admin.pedido_estado`. With JavaScript the form posts JSON; without it, a normal form POST still
works.

### `admin/pedido_detalle.html` — `admin.pedido_detalle` (`GET /admin/pedidos/<int:pedido_id>`)

Context: `pedido` (a `Pedido` with `detalles`) and `estados`. Shows contact, method, delivery
type/address, line items (`producto.nombre`, `cantidad`, `precio_unitario`, `subtotal()`), total,
and a state form targeting `admin.pedido_estado`.

### `admin/productos.html` — `admin.productos` (`GET /admin/productos`)

Context: `productos` (all `Producto`, active or not) and `low_stock` (threshold `5`). Rows show
thumbnail, name, category, price, stock, active state and actions. Stock `<= low_stock` renders an
amber `N · Bajo` pill plus the screen-reader text `¡Bajo stock!` (RF-14).

Actions:

- Edit link to `admin.producto_editar`.
- Active toggle: a POST form to `admin.producto_toggle` whose submit button is a switch
  (`role="switch"`, `aria-checked`, `aria-label="Activo: <nombre>"`).
- Delete: an icon button (`data-modal-open`) that opens a shared `confirm_modal` dialog. The
  dialog's POST form targets `admin.producto_eliminar` with the CSRF token.

### `admin/producto_form.html` — `admin.producto_nuevo` / `admin.producto_editar`

Both endpoints: `GET|POST /admin/productos/nuevo` and
`GET|POST /admin/productos/<int:producto_id>/editar`.

Context: `form` (`ProductoForm`), `producto` (`None` when creating), `categorias` (list).

Form fields (`multipart/form-data`): `csrf_token`, `nombre`, `descripcion`, `ingredientes`,
`precio` (decimal, >= 0), `stock` (integer, >= 0), `categoria_id` (select of existing
categories), `activo` (checkbox, checked by default on create), `imagen` (optional file, one of
png/jpg/jpeg/webp). Uploads are stored under
`current_app.config["UPLOAD_FOLDER"]` (2 MB limit, random filename, header-byte verification)
and persisted on the product as `img/productos/uploads/<random>.<ext>`.

The image input carries `data-preview="imagen-preview"`; `admin.js` reads the selected file with
`FileReader` and shows it in `#imagen-preview` (the current image is preloaded on edit).

The checkbox is followed by a hidden `activo=0` fallback so an unchecked box submits `0`; on
edit it reflects the product's current state. The list activation toggle keeps working.

### `admin/categorias.html` — `admin.categorias` (`GET|POST /admin/categorias`)

Context: `categorias` (list, alphabetical) and `form` (`CategoriaForm`). The POST half creates a
category. Form field: `nombre` (required, max 80, unique case-insensitive).

Each category row keeps its color-count pill and two actions:

- Inline edit: a `<details>` disclosure whose summary is "Editar". The inner form posts `nombre`
  to `admin.categoria_editar` with the CSRF token; "Cancelar" simply closes the disclosure.
- Delete: an icon button (`data-modal-open`) that opens a shared `confirm_modal` dialog posting
  to `admin.categoria_eliminar`. Deletion is refused with a flash message when the category still
  has products.

`admin.categoria_editar` also has a standalone page (`admin/categoria_form.html`) so the inline
form degrades to a normal page if JavaScript is disabled.

### `admin/categoria_form.html` — `admin.categoria_editar` (`GET|POST /admin/categorias/<int:categoria_id>/editar`)

Context: `form` (`CategoriaForm`) and `categoria`. Field: `nombre`.

### `admin/clientes.html` — `admin.clientes` (`GET /admin/clientes`)

Context: `clientes`, list of `(Cliente, pedidos)` tuples where `pedidos` is the number of orders
placed by that client. Columns: nombre, correo, teléfono, fecha_registro, pedidos (RF-18).

## v0 adaptation notes

The v0 admin export in `.v0/` is a Next.js/React prototype. Only its markup and Tailwind classes
were translated; React components, shadcn/base-ui primitives, `cva` variants, and mock data were
not ported. Deliberate differences from v0:

- The dashboard period control is three links (`?periodo=…`) rather than a `<select>` so it works
  without JavaScript; the CSV button keeps the current period.
- Category editing is inline with a `<details>` disclosure (v0 used an inline state toggle); the
  standalone edit page remains available.
- Delete confirmations use the shared `confirm_modal` macro (POST form + CSRF) instead of v0's
  client-side dialog state.
- The pedidos table becomes a stack of cards on mobile (`grid` rows) and a real table on `lg+`.
- The image preview is client-side only; the file is not uploaded until the form is submitted.



### `admin.datos_graficas` (`GET /admin/api/graficas?periodo=dia|semana|mes`)

Response (`application/json`):

```json
{
  "periodo": "dia",
  "metodos": {"labels": ["Web", "WhatsApp"], "values": [1, 2]},
  "productos": {"labels": ["Pan campesino"], "values": [3]},
  "ventas": {"dia": 0.0, "semana": 0.0, "mes": 0.0},
  "total": 0.0,
  "numero_pedidos": 0
}
```

### `admin.pedido_estado` (`POST /admin/pedidos/<int:pedido_id>/estado`)

Accepts a form field or JSON body field `estado`. Uses `Pedido.cambiar_estado`; an invalid
transition leaves the order unchanged. A normal form POST redirects back to
`admin.pedido_detalle` with an error flash; a JSON request (`Content-Type: application/json` or
`X-Requested-With: XMLHttpRequest`) receives `200 {"ok": true, "estado": "..."}` or
`400 {"ok": false, "error": "..."}`.

## CSV export

### `admin.exportar_csv` (`GET /admin/reportes.csv?periodo=dia|semana|mes`)

Returns `text/csv; charset=utf-8` as `reporte-<periodo>.csv`. Columns:
`Pedido, Fecha, Estado, Método, Entrega, Cliente, Contacto, Teléfono, Total`; then a blank line
and `Producto más vendido, Unidades, Ingresos` for the top 10 products (revenue formatted as
`0.00`). Every cell beginning with
`=`, `+`, `-`, or `@` is prefixed with `'` to prevent spreadsheet formula injection (RF-19).

## Notes

- The CSV order listing builds its date-range query in the route because `GeneradorReportes`
  (owned by T1) exposes aggregates only and services were outside this task's edit surface.
- `/admin` (dashboard) collects every aggregate from `GeneradorReportes`; no metric is
  recomputed in the route.
