"""Request forms for the customer-facing routes."""

from flask_wtf import FlaskForm
from wtforms.meta import DefaultMeta


class CustomerForm(FlaskForm):
    class Meta(FlaskForm.Meta):
        locales = ("es",)

        def get_translations(self, form):
            return DefaultMeta.get_translations(self, form)
