"""Template tags. Built in to every template, so no ``load`` is needed."""

from django import template

from .policy import access_to
from .policy import can as user_can

register = template.Library()


@register.simple_tag(takes_context=True)
def can(context, code, obj=None):
    """``{% can 'assets.edit' asset as editable %}`` for the signed-in user."""
    return user_can(context['request'].user, code, obj)


@register.simple_tag(takes_context=True)
def reaches_all(context, code):
    """Whether this permission covers every record, so that a count is complete."""
    return access_to(context['request'].user, code).everything
