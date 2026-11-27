# Panadería La Espiga

Aplicación web para una panadería con catálogo público, carrito, pedidos web o por WhatsApp y un panel para gestionar productos, pedidos y ventas.

This bakery storefront supports pickup and delivery, with payment in store or on delivery. It records orders before opening WhatsApp and does not process online payments.

**Stack:** Python 3.14, Flask, SQLAlchemy, SQLite, Flask-Login, Flask-WTF, Jinja2, Tailwind CSS, vanilla JavaScript, Chart.js, Pillow, and pytest.

## Run locally

From the repository root, using Python 3.14:

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python seed.py
.venv/bin/python run.py
```

Open <http://127.0.0.1:5000>. The seed creates the schema, sample categories and products, and a local administrator. Set `ADMIN_EMAIL` to override the default `admin@example.com` and `ADMIN_PASSWORD` to override the development password before the first seed. Rerunning the seed with the same email does not reset its password. Changing the email does not rename the existing account.

## Environment variables

See [`.env.example`](.env.example). Set values in `.env` locally or in the process environment for deployment.

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Signs Flask sessions and CSRF tokens. Required in production. |
| `SQLALCHEMY_DATABASE_URI` | Preferred SQLAlchemy connection URL. The default SQLite file is `instance/panaderia.db`. |
| `DATABASE_URL` | Fallback URL when `SQLALCHEMY_DATABASE_URI` is unset or empty. |
| `WHATSAPP_NUMERO` | Bakery WhatsApp number in international format, with digits only. Set the real number before taking orders. |
| `PANADERIA_DIRECCION` | Bakery address shown in the storefront footer. Optional; defaults to empty. |
| `PANADERIA_HORARIO` | Opening hours shown in the footer. Optional; defaults to empty. |
| `PANADERIA_INSTAGRAM` | Instagram profile URL. Optional; defaults to empty. Only absolute HTTP or HTTPS URLs are shown. |
| `PANADERIA_FACEBOOK` | Facebook page URL. Optional; defaults to empty. Only absolute HTTP or HTTPS URLs are shown. |
| `ADMIN_EMAIL` | Seed administrator email. Defaults to `admin@example.com`. |
| `ADMIN_PASSWORD` | Initial seed administrator password. Use a unique password outside local development. |

## Development vs production

- **Development:** `run.py` starts Flask's local server. If `SECRET_KEY` is unset, the app logs a warning and uses a stable development-only key. If `ADMIN_PASSWORD` is unset, the development seed uses `admin123`. Do not expose either default or the demo database publicly.
- **Production:** Use `create_app("production")` with a production WSGI server behind HTTPS, not `run.py`. Set a private, persistent `SECRET_KEY` shared by all workers, a production database URL and the real WhatsApp number. Cookies marked Secure require HTTPS. Provision an administrator with a unique password; the demo seed commands above are for local use. Keep database and image uploads on persistent storage.

## Run tests

```sh
.venv/bin/pytest -q
```

The suite uses isolated SQLite databases. The concurrent checkout test uses a temporary file-backed database so each checkout can use a separate connection.

## Roles

- **Visitor:** Browse the catalog, use the cart, and place a WhatsApp order with contact details.
- **Customer:** Check out on the web, manage a profile, and view order history.
- **Administrator:** Manage products, categories and orders, see sales and customer reports, and export CSV. Product images are stored as still images with upload metadata removed.

## Project structure

| Path | Responsibility |
| --- | --- |
| `app/models/`, `app/services/` | Domain objects, data models, ordering, reporting, and image processing |
| `app/routes/`, `app/forms/` | HTTP endpoints and form validation |
| `app/templates/`, `app/static/` | Jinja views, JavaScript, styles, and images |
| `config.py`, `run.py`, `seed.py` | Configuration, local startup, and sample data |
| `tests/` | Domain, HTTP, and checkout concurrency tests |
