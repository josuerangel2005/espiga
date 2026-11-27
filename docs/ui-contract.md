# Customer UI contract

The v0 storefront is rendered by Flask/Jinja. Keep endpoint names, form field names, context
keys, and the JSON/CSRF contract unchanged when editing the presentation. Run
`npm run build:css` after changing Tailwind classes or theme tokens.

## Shared shell

`base.html` receives `nav_categorias` (categories sorted by name), `cart_count` (total units),
and `admin_dashboard` (whether the endpoint exists). It uses `current_user`, the Flask flash
messages, and `csrf_token()`. Child templates override `title` and `content`. The search form
submits `q`, the selected `categoria`, and an explicit `orden` (when present) to `catalogo.index`. The logout form submits a CSRF token to
`auth.logout` (POST). The Panel link is shown only to admins when the endpoint exists.

The footer context processor exposes `footer_direccion`, `footer_horario`, `footer_instagram`,
and `footer_facebook` from the matching `PANADERIA_*` settings. Empty values are omitted.
Social links require an absolute HTTP or HTTPS URL with a hostname and render with
`rel="noopener noreferrer"`.

`auth/_campos.html` renders a Flask-WTF form, including its CSRF field and validation errors.
Its optional suffix disambiguates element IDs without changing submitted field names.
`catalogo/_productos.html` exports `lista(productos, orden=none)` and `agregar(producto)` for the catalog views.

## Shared components and hooks

| Macro | Contract |
| --- | --- |
| `_icons.html: icon(name, class="size-5")` | Inline, decorative Lucide SVG; an unknown name renders nothing. |
| `_ui.html: button(label, variant="primary", type="button", href=None, icon=None, attrs={})` | Renders a button, or a link when `href` is set. Variants: primary, outline, ghost, danger, whatsapp. Use template-authored attribute names in `attrs`. |
| `estado_badge(estado)`, `metodo_badge(metodo)` | Accept an enum or its value and render the localized label. |
| `field_errors(field, id=None)` | Renders errors at `<id>-errors`, defaulting to the field ID. Reference it with `aria-describedby` when errors exist. |
| `flash_messages()` | Renders escaped flash text with alert/status semantics. |
| `confirm_modal(id, title, body, action_url)` | Renders a labeled native dialog with a CSRF-protected POST confirm form. |

- `data-toggle="<id>"` controls a panel and updates the trigger's `aria-expanded`. Set
  `aria-controls`, initial `aria-expanded="false"`, and the panel's initial `hidden` attribute.
- `data-modal-open="<id>"` opens a matching native `dialog`; `data-modal-close` closes its
  containing dialog. Escape closes an open dialog or expanded navigation; focus returns to its trigger.
- `data-reopen` opens the WhatsApp dialog when server validation returns field errors.
- `data-entrega="<address-id>"` on the delivery selector toggles the corresponding address field
  (wrapped in `data-direccion`) and its required state.

## Page templates

| Endpoint | Template | Context and inputs |
| --- | --- | --- |
| `catalogo.index` · GET `/` | `catalogo/index.html` | `productos` (active), `categoria` (selected ID or null), `q` (search text), `orden` (validated sort or null). |
| `catalogo.detalle` · GET `/producto/<id>` | `catalogo/detalle.html` | `producto`, `relacionados` (up to four active products in the same category), `orden` (validated sort or null, for catalog links only). |
| `auth.registro` · GET/POST `/registro` | `auth/registro.html` | `form`: `nombre`, `correo`, `telefono`, `password`, `confirmacion`. |
| `auth.login` · GET/POST `/login` | `auth/login.html` | `form`: `correo`, `password`. Keep the optional `next` query parameter on form submission. |
| `auth.perfil` · GET/POST `/perfil` | `auth/perfil.html` | `form`: `nombre`, `telefono`, `direccion`. Separate `password_form`: `password_actual`, `password`, `confirmacion`. |
| `carrito.index` · GET `/carrito` | `carrito/index.html` | `carrito` (JSON snapshot shape below), `web_form` (customers only), `whatsapp_form`. Both order forms have `tipo_entrega` (`RECOGIDA` / `DOMICILIO`) and `direccion_entrega` (required for delivery; prefilled for customers). Visitor WhatsApp form additionally has `nombre_contacto` and `telefono_contacto`. |
| `carrito.confirmado` · GET `/pedido/<id>/confirmado` | `pedidos/confirmado.html` | `pedido`, with its persisted details and prices. Owner or originating visitor session only. |
| `carrito.mis_pedidos` · GET `/mis-pedidos` | `pedidos/historial.html` | `pedidos` for the current customer, newest first. |
| App error handlers · HTTP 403 / 404 | `errors/403.html`, `errors/404.html` | No additional context. |

The catalog sort form submits `orden=precio_asc|precio_desc|nombre` and preserves
`categoria` and `q`. Missing or invalid sort values use the existing name-then-ID order,
which is also the tie-breaker for price sorts. Catalog navigation retains an explicit sort.
The catalog currently lists all results without pagination.

Submit order forms to `carrito.pedido_web` (POST `/pedido/web`) or `carrito.pedido_whatsapp`
(POST `/pedido/whatsapp`). Validation failures re-render the cart with HTTP 400 and keep the
cart contents. Success clears the cart and redirects to confirmation or to the generated WhatsApp
link. If the WhatsApp number is invalid, the order is still saved and confirmation explains why
WhatsApp could not open. Set `WHATSAPP_NUMERO` to the bakery's international number before use.

## Cart JSON API

All URLs are same-origin. POST requests send JSON and the `X-CSRFToken` header from
`<meta name="csrf-token">`.

| Method and URL | Endpoint | JSON request body |
| --- | --- | --- |
| GET `/api/carrito` | `carrito.api_carrito` | None. |
| POST `/api/carrito/agregar` | `carrito.agregar` | Integer `producto_id`; positive integer `cantidad` (defaults to 1). Adds to any existing quantity. |
| POST `/api/carrito/actualizar` | `carrito.actualizar` | Integer `producto_id` and positive integer `cantidad`. Replaces the quantity. |
| POST `/api/carrito/quitar` | `carrito.quitar` | Integer `producto_id`. |

Success returns `items`, `total` (decimal string), and `count` (total units). Each item has
`producto_id`, `cantidad`, `nombre`, `precio` (decimal string or null if deleted), `subtotal`
(decimal string), `disponible` (boolean), and `imagen` (static URL or null). The cart page
uses the same snapshot and displays a placeholder when `imagen` is null. The WhatsApp dialog
contains order fields but does not list items.

Invalid mutations return HTTP 400 with `error`;
CSRF failures may use Flask's default HTTP 400 response.

`carrito.js` reads `data-cart-add`, `data-cart-edit`, or `data-cart-remove` as the product ID,
and `data-cart-url` as the action URL. An add button inside `data-cart-purchase` uses that group's `name="cantidad"` input;
catalog cards use the API's default quantity. It updates `#cart-count[data-cart-count]` and reports feedback through
`data-cart-status`. Quantity edits and removals reload the cart page after success.
