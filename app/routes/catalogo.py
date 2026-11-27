from flask import Blueprint, render_template

bp = Blueprint("catalogo", __name__)


@bp.get("/")
def index():
    return render_template("catalogo/index.html")
