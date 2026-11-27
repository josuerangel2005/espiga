# UI contract — Admin panel (T3)

Provisional markup for the administration panel. It is written with Tailwind CDN classes and
extends `base.html` through `admin/base_admin.html`. Endpoint names, template names, context
keys, form field names, and the CSRF meta tag are the contract the v0 adaptation (T4) must
preserve.

All routes live in the `admin` blueprint with `url_prefix="/admin"` and are protected by the
`admin_required` decorator in `app/security.py`:

- Anonymous request → redirect to `auth.login` (`/login`) with `?next=<path>`.
- Logged-in non-admin → HTTP 403.

## CSRF

`base.html` exposes `<meta name="csrf-token" content="...">`. Every HTML form includes the
Flask-WTF CSRF field (`{{ form.hidden_tag() }}` or a hidden `csrf_token` input). JSON POSTs from
`app/static/js/admin.js` send the token in the `X-CSRFToken` header (helper
`window.adminPostJSON`). No user-supplied value is rendered with `|safe`.

## Templates

### `admin/base_admin.html`

Extends `base.html`. Defines the `admin` block for child content and a navigation bar with
`admin.dashboard`, `admin.pedidos`, `admin.productos`, `admin.categorias`, `admin.clientes`, and
`admin.exportar_csv`. No view-supplied variables.

### `admin/dashboard.html` — `admin.dashboard` (`GET /admin`)

Context:

- `periodo`: selected period, one of `dia`, `semana`, `mes` (invalid values fall back to `dia`).
- `periodos`: tuple `("dia", "semana", "mes")`.
- `resumen`: dict from `GeneradorReportes`:
  - `ventas_periodo`, `ventas_dia`, `ventas_semana`, `ventas_mes`, `total_vendido` (`Decimal`).
  - `numero_pedidos` (int).
  - `comparacion`: `{"WEB": int, "WHATSAPP": int}`.
  - `top_productos`: list of `(nombre, unidades)` tuples, max 5.

The period selector uses `?periodo=dia|semana|mes`. Loads Chart.js from CDN and
`static/js/admin.js` (context element `#admin-dashboard` with `data-periodo`). Chart canvases:
`#chart-metodos` (doughnut) and `#chart-productos` (bar).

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
name, category, price, stock, active state and actions: edit link, toggle form
(`admin.producto_toggle`), delete form (`admin.producto_eliminar`). Stock `<= low_stock` is
highlighted with the text `¡Bajo stock!` (RF-14).

### `admin/producto_form.html` — `admin.producto_nuevo` / `admin.producto_editar`

Both endpoints: `GET|POST /admin/productos/nuevo` and
`GET|POST /admin/productos/<int:producto_id>/editar`.

Context: `form` (`ProductoForm`), `producto` (`None` when creating), `categorias` (list).

Form fields (`multipart/form-data`): `csrf_token`, `nombre`, `descripcion`, `ingredientes`,
`precio` (decimal, >= 0), `stock` (integer, >= 0), `categoria_id` (select of existing
categories), `imagen` (optional file, one of png/jpg/jpeg/webp). Uploads are stored under
`current_app.config["UPLOAD_FOLDER"]` (2 MB limit, random filename, header-byte verification)
and persisted on the product as `img/productos/uploads/<random>.<ext>`.

### `admin/categorias.html` — `admin.categorias` (`GET|POST /admin/categorias`)

Context: `categorias` (list, alphabetical) and `form` (`CategoriaForm`). The POST half creates a
category. Form field: `nombre` (required, max 80, unique case-insensitive). Each row links to
`admin.categoria_editar` and has a delete form (`admin.categoria_eliminar`). Deletion is refused
with a flash message when the category still has products.

### `admin/categoria_form.html` — `admin.categoria_editar` (`GET|POST /admin/categorias/<int:categoria_id>/editar`)

Context: `form` (`CategoriaForm`) and `categoria`. Field: `nombre`.

### `admin/clientes.html` — `admin.clientes` (`GET /admin/clientes`)

Context: `clientes`, list of `(Cliente, pedidos)` tuples where `pedidos` is the number of orders
placed by that client. Columns: nombre, correo, teléfono, fecha_registro, pedidos (RF-18).

## JSON endpoints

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
and `Producto más vendido, Unidades` for the top 10 products. Every cell beginning with
`=`, `+`, `-`, or `@` is prefixed with `'` to prevent spreadsheet formula injection (RF-19).

## Notes

- The CSV order listing builds its date-range query in the route because `GeneradorReportes`
  (owned by T1) exposes aggregates only and services were outside this task's edit surface.
- `/admin` (dashboard) collects every aggregate from `GeneradorReportes`; no metric is
  recomputed in the route.
