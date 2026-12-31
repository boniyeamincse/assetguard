"""Template tags. Built in to every template, so no ``load`` is needed."""

from django import template

from .policy import can as user_can

register = template.Library()


@register.simple_tag(takes_context=True)
def can(context, code, obj=None):
    """``{% can 'assets.edit' asset as editable %}`` for the signed-in user."""
    return user_can(context['request'].user, code, obj)
