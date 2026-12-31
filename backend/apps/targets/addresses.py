from django.core.exceptions import ValidationError

from core.utilities.addresses import Kind, network, normalise

SMALLEST_PREFIX = {4: 16, 6: 112}  # the largest range that may be a target


def normalise_target(text):
    """Like ``normalise``, and refuses what can never be a target."""
    kind, value = normalise(text)
    if kind == Kind.DOMAIN:
        if value.endswith('.localhost'):
            raise ValidationError('This computer cannot be a target.')
        return kind, value
    found = network(value)
    smallest = SMALLEST_PREFIX[found.version]
    if found.prefixlen < smallest:
        raise ValidationError(f'This range is too large. The largest is /{smallest} for IPv{found.version}.')
    if found.is_loopback or found.is_link_local or found.is_multicast or found.is_unspecified:
        raise ValidationError('Loopback, link-local and multicast addresses cannot be targets.')
    return kind, value
