"""Access-control decorators shared by the route modules."""

from functools import wraps

from flask import abort, redirect, request, url_for
from flask_login import current_user


def admin_required(view):
    """Allow only authenticated administrators.

    Anonymous visitors are redirected to the login page (RF-06) and logged-in
    users without the administrator role receive a 403 (S7).
    """

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login", next=request.path))
        if not current_user.es_admin():
            abort(403)
        return view(*args, **kwargs)

    return wrapped
