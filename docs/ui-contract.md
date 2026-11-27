# Customer UI contract

These templates are provisional. When replacing markup, preserve endpoint names, form field names,
CSRF tokens, and the cart data attributes if retaining the existing JavaScript.

## Shared shell

`base.html` receives `nav_categorias` (categories sorted by name), `cart_count` (total units),
and `admin_dashboard` (whether the endpoint exists). It uses `current_user`, the Flask flash
messages, and `csrf_token()`. Child templates override `title` and `content`. The search form
submits `categoria` and `q` to `catalogo.index`. The logout form submits a CSRF token to
`auth.logout` (POST). The Panel link is shown only to admins when the endpoint exists.

`auth/_campos.html` renders a Flask-WTF form, including its CSRF field and validation errors.
Its optional suffix disambiguates element IDs without changing submitted field names.
`catalogo/_productos.html` exports `lista(productos)` and `agregar(producto)` for the catalog views.

## Page templates

| Endpoint | Template | Context and inputs |
| --- | --- | --- |
| `catalogo.index` · GET `/` | `catalogo/index.html` | `productos` (active), `categoria` (selected ID or null), `q` (search text). |
| `catalogo.detalle` · GET `/producto/<id>` | `catalogo/detalle.html` | `producto`, `relacionados` (up to four active products in the same category). |
| `auth.registro` · GET/POST `/registro` | `auth/registro.html` | `form`: `nombre`, `correo`, `telefono`, `password`, `confirmacion`. |
| `auth.login` · GET/POST `/login` | `auth/login.html` | `form`: `correo`, `password`. Keep the optional `next` query parameter on form submission. |
| `auth.perfil` · GET/POST `/perfil` | `auth/perfil.html` | `form`: `nombre`, `telefono`, `direccion`. Separate `password_form`: `password_actual`, `password`, `confirmacion`. |
| `carrito.index` · GET `/carrito` | `carrito/index.html` | `carrito` (JSON snapshot shape below), `web_form` (customers only), `whatsapp_form`. Both order forms have `tipo_entrega` (`RECOGIDA` / `DOMICILIO`) and `direccion_entrega` (required for delivery; prefilled for customers). Visitor WhatsApp form additionally has `nombre_contacto` and `telefono_contacto`. |
| `carrito.confirmado` · GET `/pedido/<id>/confirmado` | `pedidos/confirmado.html` | `pedido`, with its persisted details and prices. Owner or originating visitor session only. |
| `carrito.mis_pedidos` · GET `/mis-pedidos` | `pedidos/historial.html` | `pedidos` for the current customer, newest first. |
| App error handlers · HTTP 403 / 404 | `errors/403.html`, `errors/404.html` | No additional context. |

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
(decimal string), and `disponible` (boolean). Invalid mutations return HTTP 400 with `error`;
CSRF failures may use Flask's default HTTP 400 response.

`carrito.js` reads `data-cart-add`, `data-cart-edit`, or `data-cart-remove` as the product ID,
and `data-cart-url` as the action URL. It updates `data-cart-count` and reports feedback through
`data-cart-status`. Quantity edits and removals reload the cart page after success.
