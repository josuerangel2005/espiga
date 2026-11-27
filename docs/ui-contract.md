# UI contract

The foundation templates are provisional. Preserve endpoint names, context keys, and the CSRF
meta tag when replacing markup.

## `base.html`

No view-supplied variables. Uses Flask's `url_for` and `get_flashed_messages`, and Flask-WTF's
`csrf_token()`. Child templates can override the `title` and `content` blocks.

## `catalogo/index.html`

Rendered by `catalogo.index` (`GET /`). No view-supplied variables in T1.

## `errors/403.html`

Rendered by the app's forbidden handler with status 403. No view-supplied variables.

## `errors/404.html`

Rendered by the app's not-found handler with status 404. No view-supplied variables.
